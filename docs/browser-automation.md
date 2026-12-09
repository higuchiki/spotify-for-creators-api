# Browser Automation

Almost everything in the Episode Wizard can be done through the REST API —
including media upload and scheduling (see
[REST API → Media Upload Flow](rest-api.md#media-upload-flow-audio-video)).
Browser automation with [Playwright](https://playwright.dev/) remains useful
for the few operations the API refuses, and as a fallback when an internal
endpoint changes.

---

## When to Use Browser Automation vs API

Use the REST / GraphQL API whenever possible — it is faster, more reliable,
and requires no headless browser. Fall back to Playwright only for operations
that have no working API route.

| Operation | Preferred approach |
|-----------|-------------------|
| Read episode metadata | REST API (`/overview`) |
| Update title, description, publish date of a draft or scheduled episode | REST API (`/update`) |
| Create an episode, upload audio/video, schedule it | REST API (1-S → 6-A…6-D → 1-C). The wizard below is the UI equivalent |
| Replace the audio of a published episode | REST API (6-A…6-D only) |
| Change the publish date of a *published* episode | **Playwright** (REST `/update` is blocked by the server for already-published episodes) |
| Comment moderation | GraphQL API |

---

## Authentication

Playwright uses the same `sp_dc` cookie described in the
[Authentication](auth.md) page — no login interaction is needed at runtime.

```python
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    # Pin the locale: the selectors below match English UI text
    # ("Next", "Schedule", "June 2026"). See "Keep the UI in English".
    context = browser.new_context(locale="en-US", timezone_id="Asia/Tokyo")

    context.add_cookies([
        {
            "name": "sp_dc",
            "value": sp_dc,
            "domain": ".spotify.com",
            "path": "/",
            "secure": True,
            "httpOnly": True,
            "sameSite": "None",
        },
    ])

    # Register the overlay sweeper BEFORE the first page load
    # (OVERLAY_SWEEPER is defined in "Removing Overlays" below).
    context.add_init_script(OVERLAY_SWEEPER)

    page = context.new_page()
    page.goto(f"https://creators.spotify.com/pod/show/{show_id}/episode/wizard")

    # ... every step below runs here, inside the `with` block ...

    browser.close()
```

`sp_dc` and `show_id` are the values from the [Authentication](auth.md)
page. The step-by-step snippets that follow are fragments: they all use this
`page` object and must run **inside** the `with sync_playwright()` block,
before `browser.close()`.

### Keep the UI in English

The wizard is localised. If the browser reports another language — for
example when you launch the installed Chrome (`channel="chrome"`) on a
Japanese system — button labels and month names are translated and
`button:has-text('Next')` or a `"%B %Y"` month comparison stop matching.
Create the context with `locale="en-US"` and set `timezone_id` to the zone
you schedule in.

---

## Episode Wizard — Step by Step

The Episode Wizard is a multi-step React SPA at:

```
https://creators.spotify.com/pod/show/{SHOW_ID}/episode/wizard
```

!!! warning "Always embed your Show ID in the URL"
    The generic URL (`https://creators.spotify.com/pod/dashboard/episode/wizard`,
    no show ID) automatically selects **the last show you used**. If you
    manage multiple shows this silently uploads to the wrong one. Always use
    the show-specific URL.

To resume a draft that an earlier run left unfinished, open

```
https://creators.spotify.com/pod/show/{SHOW_ID}/episode/{EPISODE_ID}/wizard
```

where `{EPISODE_ID}` is the draft's Anchor ID. The wizard reopens at the
Details step with the uploaded media still attached.

### Step 1: File Upload

The file input is hidden from view but can still receive files via
`set_input_files()`.

```python
# Primary selector
file_input = page.query_selector("#uploadAreaInput")

# Fallback
if not file_input:
    file_input = page.wait_for_selector(
        "input[type=file]", state="attached", timeout=15000
    )

file_input.set_input_files("/path/to/episode.mp3")
```

!!! warning
    Do **not** use `input[type=file][accept*=audio]`. The `accept` attribute
    value is `'.mp3, .m4a, ...'` — it does not contain the string `audio`,
    so that selector never matches.

### Step 2: Detecting Upload Completion

After the file is set, the UI automatically advances to the Details step.
Wait for the completion signal before proceeding.

```python
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

try:
    # Wait for "Preview ready!" text — up to 5 minutes for large files
    page.wait_for_selector("text=Preview ready!", timeout=300000)
except PlaywrightTimeoutError:
    # Fallback: the text may have changed — accept the title input instead
    page.wait_for_selector("#title-input", state="visible", timeout=30000)
```

### Step 3: Title Input

```python
title_input = page.wait_for_selector("#title-input", state="visible", timeout=10000)
title_input.click()
title_input.fill("Your Episode Title")
```

### Step 3: Description Input (Slate.js)

S4C uses a Slate.js rich-text editor for the description field. Standard
Playwright text-entry methods (`fill()`, `keyboard.type()`) do not update
React's internal state — only the DOM changes, so the value is silently
discarded on submit.

!!! note "Why React Fiber?"
    React keeps its own virtual DOM tree separate from the browser DOM.
    `fill()` writes to the browser DOM but bypasses the virtual DOM, so
    React never registers the change. Traversing the Fiber tree lets you
    call the editor's own `insertText` method, which updates both trees
    simultaneously.

```python
desc_js = """(text) => {
    const ed = document.querySelector(
        "div[contenteditable='true'][data-slate-editor='true']"
    );
    if (!ed) return 'editor not found';
    const fk = Object.keys(ed).find(
        k => k.startsWith('__reactFiber') || k.startsWith('__reactInternalInstance')
    );
    if (!fk) return 'fiber not found';
    let cur = ed[fk];
    let sl = null;
    for (let i = 0; i < 100 && cur; i++) {
        if (cur.memoizedProps?.editor?.insertText) {
            sl = cur.memoizedProps.editor;
            break;
        }
        cur = cur.return;
    }
    if (!sl) return 'slate not found';
    const start = sl.start([]);
    const end   = sl.end([]);
    sl.select({ anchor: start, focus: end });
    sl.insertText(text);
    return 'ok';
}"""

result = page.evaluate(desc_js, "Your episode description here.")
assert result == "ok", f"Description insert failed: {result}"
```

!!! note
    If you need to preserve HTML formatting (links, line breaks) in the
    description, write the HTML with the REST API `/update` endpoint (the
    `description` field, 1-C) after the wizard completes. The Slate.js
    approach inserts plain text only.

### Before Any Click: Removing Overlays (OneTrust, Braze)

Two overlays can sit on top of the wizard and swallow clicks, so that
`click()` waits and times out after 30 seconds:

- the **OneTrust** cookie-consent banner, and
- **Braze in-app messages** — announcement modals that S4C shows from time
  to time (`div.ab-iam-root` containing `iframe[title="Modal Message"]`, plus
  a `.ab-page-blocker` backdrop; first hit 2026-11-11).

Remove OneTrust from the DOM right after `page.goto(...)`, **before the first
click of Step 1** (and again whenever a click starts timing out):

```python
page.evaluate("""() => {
    const ids = [
        'onetrust-consent-sdk',
        'onetrust-banner-sdk',
        'onetrust-pc-dark-filter',
    ];
    ids.forEach(id => {
        const el = document.getElementById(id);
        if (el) el.remove();
    });
    document.body.style.overflow = '';
}""")
```

Braze modals appear at unpredictable moments, so removing them once is not
enough. Define the script below at the top of your program; the
[authentication example](#authentication) registers it with
`context.add_init_script(OVERLAY_SWEEPER)` **before** the first page load,
so the modals are removed the instant they are inserted:

```python
OVERLAY_SWEEPER = """
(() => {
  const SELECTORS = ['.ab-iam-root', '.ab-page-blocker',
                     '#onetrust-consent-sdk', '#onetrust-banner-sdk',
                     '#onetrust-pc-dark-filter'];
  const sweep = () => SELECTORS.forEach(
      sel => document.querySelectorAll(sel).forEach(el => el.remove()));
  // Observe `document` itself: at init-script time <html> may not exist yet.
  new MutationObserver(sweep).observe(document,
                                      {childList: true, subtree: true});
  sweep();
})();
"""
```

### Step 4: Next Button → Review

```python
next_btn = page.wait_for_selector("button:has-text('Next')", timeout=10000)
next_btn.click()

# Do NOT use wait_for_load_state("networkidle") — it times out on SPAs.
# Wait for a DOM element in the next step instead.
page.wait_for_selector("#publish-date-now", state="attached", timeout=20000)
```

### Step 5: Scheduled Publish

The "Schedule for later" radio button is visually hidden — click its
`<label>` instead.

```python
schedule_label = page.query_selector("label[for='publish-date-schedule']")
if schedule_label:
    schedule_label.click()
else:
    # Fallback: trigger click via JavaScript
    page.evaluate("() => { document.getElementById('publish-date-schedule').click(); }")
```

### Step 5: Date Picker

```python
# Open the calendar
date_btn = page.wait_for_selector(
    "button[class*='calendarDatePicker'], "
    "div[class*='calendarDatePicker__wrapper'] button",
    timeout=8000,
)
date_btn.click()

# Read the currently displayed month
caption_sel = (
    "div[class*='CalendarMonth'][data-visible='true'] "
    "div[class*='CalendarMonth_caption'] > strong"
)
current_month_text = page.text_content(caption_sel)  # e.g. "June 2026"

# Navigate months if needed
page.click("div[class*='calendarDatePicker__navIcon--left']")   # previous month
page.click("div[class*='calendarDatePicker__navIcon--right']")  # next month

# Click the target day (no zero-padding — "1", "15", not "01")
day = "15"   # day of month to schedule, as a string
day_sel = (
    f"xpath=//div[contains(@class, 'CalendarMonth') and @data-visible='true']"
    f"//td[text()='{day}']"
)
page.click(day_sel)
```

### Step 5: Time Picker

`fill()` and `keyboard.type()` do not update React-controlled inputs.
Use React Fiber to invoke `onChange` directly, then use the native
`select_option()` for AM/PM (which correctly fires React's synthetic event).

```python
# Hour (12-hour format — zero-padded string, e.g. "06" for 6 AM)
page.wait_for_selector("input[data-testid='hour-picker']", timeout=5000)
page.evaluate("""(hourVal) => {
    const input = document.querySelector('input[data-testid="hour-picker"]');
    const fk = Object.keys(input).find(
        k => k.startsWith('__reactFiber') || k.startsWith('__reactInternalInstance')
    );
    let cur = input[fk];
    for (let i = 0; i < 20 && cur; i++) {
        if (cur.memoizedProps?.onChange) {
            cur.memoizedProps.onChange({ target: { value: hourVal } });
            return 'ok';
        }
        cur = cur.return;
    }
    return 'onChange not found';
}""", "06")

# Minute
page.evaluate("""(minVal) => {
    const input = document.querySelector('input[data-testid="minute-picker"]');
    const fk = Object.keys(input).find(
        k => k.startsWith('__reactFiber') || k.startsWith('__reactInternalInstance')
    );
    let cur = input[fk];
    for (let i = 0; i < 20 && cur; i++) {
        if (cur.memoizedProps?.onChange) {
            cur.memoizedProps.onChange({ target: { value: minVal } });
            return 'ok';
        }
        cur = cur.return;
    }
}""", "00")

# AM/PM — select_option() correctly fires React's synthetic onChange
page.select_option("select[aria-label='Meridiem picker']", "AM")
```

### Step 6: Schedule Button

After selecting "Schedule for later", the Publish button becomes a Schedule
button.

```python
schedule_btn = page.wait_for_selector(
    "button:has-text('Schedule')", timeout=10000
)
schedule_btn.click()
```

---

## Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| `input[type=file][accept*=audio]` not found | The `accept` attribute value is `'.mp3, .m4a, ...'` — no `audio` substring | Use `#uploadAreaInput` instead |
| File uploads to the wrong show | The generic wizard URL selects the last-used show | Embed the Show ID in the URL |
| Slate.js description is empty after submit | `fill()` / `keyboard.type()` bypass React's virtual DOM | Use the React Fiber `insertText` approach above |
| Time picker value not saved | React-controlled inputs ignore direct DOM writes | Use React Fiber `onChange` for hour/minute |
| `wait_for_load_state("networkidle")` times out | SPA internal navigation never reaches network-idle | Wait for a specific DOM element in the next step |
| Description HTML formatting lost | Slate.js stores plain text; HTML tags are stripped | Use the REST API `/update` endpoint (`description`, 1-C) after the wizard |
| `publishOn` is `1970-01-01T00:33:46Z` | `publishOn` was sent to REST `/update` as an ISO 8601 **string**; the server keeps only the leading digits (`"2026"` → 2026 seconds) | Send `publishOn` as an integer of Unix **seconds** (see [REST 1-C](rest-api.md#1-c-update-episode-title-description-publish-date)); repair an affected episode by resending it, or by re-scheduling in the S4C UI |
| `click()` times out after 30 s although the button is visible | A Braze announcement modal or the OneTrust banner covers the page | Remove overlays with the init script in [Before Any Click](#before-any-click-removing-overlays-onetrust-braze) |
| `button:has-text('Next')` or the month caption never matches | The UI is rendered in the system language (common with `channel="chrome"`) | Create the context with `locale="en-US"` |
| A failed run left an untitled draft | The episode record is created before the details are filled in | Reopen `/pod/show/{SHOW_ID}/episode/{EPISODE_ID}/wizard`, or delete the draft (REST 1-Z) |
