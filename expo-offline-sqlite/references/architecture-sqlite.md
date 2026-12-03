# Offline SQLite Architecture & App Bootstrapping

This reference defines the `src/db/`, `src/utils/backup.ts`, and `src/app/_layout.tsx` patterns for 100% offline Expo / React Native apps.

## 1. File Responsibilities (`src/db/`)

| File | Responsibility |
|---|---|
| `src/db/schema.ts` | TypeScript entity interfaces, backup payload interfaces, `RestoreMode = 'merge' \| 'replace'`, and `SCHEMA_SQL` DDL string |
| `src/db/database.ts` | Lazy singleton `getDatabase()` via `openDatabaseSync`, executing `SCHEMA_SQL` and idempotent `runMigrations(db)` |
| `src/db/repository.ts` | All SQL reads/writes, `app_settings` KV helpers, transactions + prepared statements for bulk writes, `getStats()`, `resetAllData()`, and `exportAllData()` / `importBackupData()` |
| `src/db/DataContext.tsx` | Tiny React Context holding `{ revision, notifyDataChanged }` so screens re-query SQLite immediately after any mutation |

---

## 2. Schema Rules (`src/db/schema.ts`)

Always start `SCHEMA_SQL` with foreign key enforcement and Write-Ahead Logging (WAL):

```sql
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
```

- **Why WAL + `foreign_keys = ON`:** WAL makes concurrent reads and writes dramatically faster and safer against power-loss corruption on mobile flash storage; SQLite disables foreign keys per connection unless enabled explicitly.
- **Always include an `app_settings` key-value table** so Theme Mode, Language, or small preferences persist locally in the same SQLite database without adding `@react-native-async-storage/async-storage`:
  ```sql
  CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY NOT NULL,
    value TEXT NOT NULL
  );
  ```
- **Standard entity columns:** `id INTEGER PRIMARY KEY AUTOINCREMENT`, `created_at INTEGER NOT NULL`, `updated_at INTEGER NOT NULL` (Unix epoch ms via `Date.now()`), `FOREIGN KEY (...) REFERENCES ... ON DELETE CASCADE` for parent-child data.
- **Indexes:** Create `IF NOT EXISTS` indexes on every foreign key and frequently searched/sorted text column (using `COLLATE NOCASE` for name sorting).

---

## 3. Singleton & Idempotent Migrations (`src/db/database.ts`)

```ts
import { openDatabaseSync, type SQLiteDatabase } from 'expo-sqlite';
import { SCHEMA_SQL } from './schema';

const DATABASE_NAME = '<app-slug>.db';

let dbInstance: SQLiteDatabase | null = null;

function runMigrations(db: SQLiteDatabase): void {
  // Inspect existing columns via PRAGMA table_info(<table>) before ALTER TABLE
  // Clean conflicting legacy rows before adding partial UNIQUE indexes
  // Keep every migration idempotent so it is safe on both fresh installs and upgrades
}

export function getDatabase(): SQLiteDatabase {
  if (!dbInstance) {
    dbInstance = openDatabaseSync(DATABASE_NAME);
    dbInstance.execSync(SCHEMA_SQL);
    runMigrations(dbInstance);
  }
  return dbInstance;
}
```

**Boot order in `src/app/_layout.tsx`:** Call `getDatabase()` eagerly at module top-level (before `<ThemeProvider>` or `<I18nProvider>` mount) so `readSavedThemeMode()` and saved language settings read synchronously on frame 1 with zero theme flash.

---

## 4. Repository Patterns (`src/db/repository.ts`)

### Settings KV (replaces AsyncStorage)
```ts
export function getSetting(key: string): string | null {
  const db = getDatabase();
  const row = db.getFirstSync<{ value: string }>(
    'SELECT value FROM app_settings WHERE key = ?',
    [key]
  );
  return row ? row.value : null;
}

export function setSetting(key: string, value: string): void {
  const db = getDatabase();
  db.runSync(
    'INSERT INTO app_settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value',
    [key, value]
  );
}
```

### Bulk Inserts & Atomic Mutations
Always wrap multi-row writes (bulk paste, backup restore, reset-all) inside `db.withTransactionSync(...)` and reuse `db.prepareSync(...)` with `try { ... } finally { stmt.finalizeSync(); }`:

```ts
db.withTransactionSync(() => {
  const stmt = db.prepareSync('INSERT INTO items (name, created_at, updated_at) VALUES (?, ?, ?)');
  try {
    for (const item of validItems) {
      stmt.executeSync([item.name, now, now]);
    }
  } finally {
    stmt.finalizeSync();
  }
});
```

- **Why:** A single transaction with a prepared statement inserts hundreds of rows in a few milliseconds instead of hundreds of disk fsyncs, and guarantees all-or-nothing integrity if anything fails.
- **Always use parameterized queries (`?`)** — never interpolate user input into SQL strings.
- **Digit-friendly search:** When searching fields that may contain formatted numbers (phones, IDs) or Arabic/Persian digits, normalize digits (`٠-٩` / `۰-۹` -> `0-9`, strip spaces/dashes/dots) and match with `LIKE ?` alongside SQL `REPLACE(...)`.
- **Natural numeric ordering:** If records have an optional numeric order/code stored as text, sort non-empty values first, then `CAST(col AS INTEGER)`, then `COLLATE NOCASE`.

---

## 5. Reactive Updates Without Heavy State Libraries (`src/db/DataContext.tsx`)

```tsx
import React, { createContext, useCallback, useContext, useMemo, useState } from 'react';

interface DataContextValue {
  revision: number;
  notifyDataChanged: () => void;
}

const DataContext = createContext<DataContextValue>({
  revision: 0,
  notifyDataChanged: () => {},
});

export function DataProvider({ children }: { children: React.ReactNode }) {
  const [revision, setRevision] = useState(0);
  const notifyDataChanged = useCallback(() => setRevision((prev) => prev + 1), []);
  const value = useMemo(() => ({ revision, notifyDataChanged }), [revision, notifyDataChanged]);
  return <DataContext.Provider value={value}>{children}</DataContext.Provider>;
}

export function useDataRevision(): DataContextValue {
  return useContext(DataContext);
}
```

**Usage in screens:**
```tsx
const { revision, notifyDataChanged } = useDataRevision();

const items = useMemo(
  () => getItems(search),
  // eslint-disable-next-line react-hooks/exhaustive-deps
  [search, revision]
);

const handleCreate = (name: string) => {
  LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut);
  createItem(name);
  notifyDataChanged();
};
```

- **Why this works so well:** Every screen (including background tabs and parent screens on the stack) reacts automatically when any mutation calls `notifyDataChanged()`. Zero cache invalidation bugs, zero extra dependencies.

---

## 6. JSON Backup & Restore (`src/utils/backup.ts`)

When the app includes backup/restore:
- **Payload shape:** Versioned JSON object `{ app: '<AppName>', version: 1, exportedAt: ISOString, ...entities }`.
- **Strict validation (`validateBackupPayload`):** Validate every object, array, and required field before touching SQLite. Return `null` on malformed/corrupt files instead of crashing.
- **Export using modern `expo-file-system` (`File`, `Paths`) + `expo-sharing`:**
  ```ts
  import { File, Paths } from 'expo-file-system';
  import * as Sharing from 'expo-sharing';

  const file = new File(Paths.cache, `<app>-backup-${dateStamp}.json`);
  if (file.exists) file.delete();
  file.create();
  await file.write(JSON.stringify(payload, null, 2));

  if (await Sharing.isAvailableAsync()) {
    await Sharing.shareAsync(file.uri, {
      mimeType: 'application/json',
      dialogTitle,
      UTI: 'public.json',
    });
  }
  ```
- **Import using `expo-document-picker` + `new File(asset.uri).text()`:**
  - Always ask the user to choose **`merge`** (skip exact duplicates, preserve existing data) vs **`replace`** (clear domain tables inside the transaction, keep `app_settings` intact) via `ConfirmDialog` showing the counts parsed from the file.
- **Note:** Always verify `expo-file-system` API against the installed Expo SDK docs (`File`/`Paths` is standard in modern Expo SDKs).

---

## 7. Root Layout Boot Sequence (`src/app/_layout.tsx`)

Follow this exact provider hierarchy and splash screen pattern:

1. Call `SplashScreen.preventAutoHideAsync().catch(() => {});` at module scope.
2. Call `getDatabase();` at module scope so SQLite tables exist before any provider reads settings.
3. Load only the 3 needed font weights (if using custom fonts) via `useFonts(...)`.
4. Hide the splash screen inside `useEffect` when `fontsLoaded || fontError`; return `null` while loading.
5. Wrap the root navigator in:
   ```tsx
   <SafeAreaProvider>
     <ThemeProvider>
       {/* Include <I18nProvider> here ONLY if i18n or Arabic/RTL is used */}
       <DataProvider>
         <RootNavigator />
       </DataProvider>
     </ThemeProvider>
   </SafeAreaProvider>
   ```
6. Inside `RootNavigator`, set `<StatusBar style={isDark ? 'light' : 'dark'} />` and `<Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.background } }} />`.
