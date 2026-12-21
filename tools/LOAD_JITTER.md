# Load jitter: measure before and after

`tools/load_jitter.js` measures how much a page moves while it loads. It reloads the current page in a full-window frame and watches the first 5 seconds. It reports:

- **cls**: cumulative layout shift. Good is under 0.1.
- **top_shifts**: the five largest shifts, with the time and the elements that moved.
- **long_tasks**: script tasks over 50 ms.
- **oceans**: when `#oceans` became visible and when it was fully shown. This is `null` on pages without it.

Nothing leaves the browser.

## When

Browser checks run only in the CME break (22:00 to 23:00 UTC) or at the weekend, in the operator's Chrome. Never run them headless on the build box.

## How

1. Open the page in Chrome. Use a normal tab with no throttling, and close DevTools' device toolbar.
2. Open DevTools, then Console. Paste the whole of `tools/load_jitter.js` and press Enter.
3. Wait about 6 seconds. The report prints, and it is kept on `window.loadJitterReport`.
4. Run it three times per page and keep the median CLS. The first run warms the cache, like a returning visitor.

To measure another page from the same tab, set the URL first:

```js
window.LOAD_JITTER = {url: "sample-report.html?industry=train"}
```

Claude can run the same file through the Claude in Chrome `javascript_tool`. The tool returns the report object.

To check a phone, use DevTools' device toolbar at 390 px wide and run it again. That is where the sidebar and gate changes matter most.

## Pages to compare

Run each one on **live** (https://io-threads.com/) and on the **preview** (the PR branch served locally, for example `python3 -m http.server 8813` in the worktree, then http://127.0.0.1:8813/).

| Page | What to look at |
|---|---|
| `sample-report.html?industry=train` | Training tab chosen at first paint; `#oceans` visible once, with no tab jump |
| `index.html` | `#oceans` cards built before they show; no header shift |
| `industries.html` | `#oceans` built before it shows |
| `services.html` | `.page-head` gated; no header shift |
| `api.html` | sidebar list hidden on phone from first paint; no header shift |

Write down for each page: CLS on live, CLS on the preview, the top shift's elements, and the time `#oceans` became visible.

## What good looks like

- CLS under 0.1 on every page above, on the preview.
- No top shift names `header.top nav.nav`, the `.envtog` theme switch or `#oceans .sp-tabs`.
- `#oceans` visible by about 1.5 s on a normal connection. The gate never hides it longer than 1.5 s.
- If the preview is not better than live on a page, do not merge. Note the page and its top shifts in the PR.
