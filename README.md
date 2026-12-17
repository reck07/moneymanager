# Money Tracker

A single-page monthly income, expense and asset tracker. It runs in the browser,
stores data in Supabase when signed in, and can also work entirely on-device for
a no-setup demo.

## Files

| File | Purpose |
|---|---|
| `index.html` | The whole app: screens, styles and logic |
| `supabase-schema.sql` | Creates the `transactions` and `assets` tables with owner-only RLS |
| `manifest.json` | PWA metadata for Add to Home Screen |
| `sw.js` | Offline app-shell cache |
| `icon-*.png`, `apple-touch-icon.png` | App icons |

## 1. Try it locally

```powershell
cd "D:\New folder"
python -m http.server 8080
```

Open <http://127.0.0.1:8080>.

It starts in **This device** mode, so you can add transactions, use the demo
rows, view the chart and download Excel without any setup.

## 2. Connect Supabase

1. Create a project at <https://supabase.com>.
2. Open **SQL Editor**, paste the contents of `supabase-schema.sql`, and run it.
3. Go to **Project Settings → API** and copy:
   - Project URL
   - `anon` public key
4. In the app, tap the **account icon** (person) or the gear icon in the top bar.
5. Choose **Supabase cloud**, paste both values, and press **Save**.
6. Sign in, or create an account.

In cloud mode the app stays locked until you sign in. The account icon turns green
when a session is active.

For a deployment where every device shares the same configuration, you can
also paste the URL and anon key into the `BUILT_IN` object near the top of the
`<script>` in `index.html`. Then deploy. Leave the in-app Settings as they are;
the built-in values are used when no saved configuration exists.

If email confirmation is enabled in Supabase, confirm the email before signing
in. If it is disabled, the app signs you in immediately.

Never put the `service_role` key in this file. Only the `anon` key belongs in a
browser app.

## 3. Daily use

- Choose a month with the arrows or the month picker.
- Add income or expenses with the form.
- Delete an entry with its ✕ button.
- Add stocks, mutual funds and other assets under **Investments & assets**. The
  app calculates invested amount, current value and gain/loss automatically.
- Download the selected month as a real `.xlsx` file. The workbook includes
  transactions, a summary, category totals, a 6-month trend and the asset list.
- Settings → currency symbol changes the display symbol.
- Use the sun/moon button in the top bar to switch between the white **Signal**
  theme and the dark **Charcoal** theme. Both use the same flat red/charcoal
  visual system.

The monthly totals are calculated from the rows for the selected month. Nothing
is reset or deleted at the end of the month, so past months stay intact.

## 4. Deploy

### Netlify

Drag this folder into <https://app.netlify.com/drop>. The `index.html` is the
entry point.

### Vercel

```powershell
cd "D:\New folder"
npx vercel
```

Choose the current directory as the project root. No build step is needed.

## 5. Security and privacy

- Category and note text is HTML-escaped before it is shown, so typed markup is
  displayed as plain text instead of running as code (XSS protection).
- Cloud sessions sign out automatically after 10 minutes without keyboard,
  pointer, touch or scroll activity. The screen rows are cleared on logout.
- The eye button in the top bar blurs every amount and total. The setting is
  remembered on that device.
- Categories are limited to 40 characters, notes to 200 characters, and amounts
  must be positive and within the database limit. Dates are validated. Asset
  names are limited to 60 characters and symbols to 20 characters.
- Delete asks for confirmation first, for transactions and asset holdings.
- Only the Supabase `anon` key belongs in the browser. Never use
  `service_role`.

## 6. Notes

- In local mode, transactions and assets are stored in this browser's
  `localStorage`.
- In cloud mode, Row Level Security means a logged-in user can only read and
  change their own transactions and assets.
- The Excel file is generated entirely in the browser.
- The service worker only runs on `https://` or `localhost`.
- The interface uses a flat red (`#E21C21`), charcoal (`#42484D`) and white
  palette with sharp corners, Raleway uppercase headings and no background
  photography or glass effects. The same system is used in both themes.
- The Raleway webfont is loaded from Google Fonts. If the app must work fully
  offline with zero third-party requests, self-host the font files instead.
