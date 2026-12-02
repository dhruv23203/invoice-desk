# Invoice Desk — ASA Case Study, PS-1 (Invoice processing: PDF → decision)

**Live app:** https://invoice-desk-xi.vercel.app (free, no login)

**Measured accuracy** on the six test invoices: 6/6 decisions and 36/36 fields with Groq on the live site (18 s for all six); 6/6 and 100% with Claude inside claude.ai; 97% of fields with no AI at all.

**Live process:** https://claude.ai/artifact/5bwPYBaFS5AdwQGNyDqxgZ
(Private until you share it from the page's **Share** menu. Reviewers need access before they can open it.)

A vendor invoice PDF goes in. A reasoned AP decision comes out, with every step visible:
**Approved for payment · Needs review · On hold · Returned to vendor**

## Run and deploy

- **Live app:** deployed on Vercel from this repository. Every push to `main` redeploys automatically.
- **AI on the public site (free):** `api/ai.js` is a small serverless function. Set `GROQ_API_KEY` (free key from console.groq.com) in Vercel → Project → Settings → Environment Variables. It reads digital invoices with `openai/gpt-oss-120b` and scans with the vision model `qwen/qwen3.8-27b` (override with `GROQ_TEXT_MODEL` / `GROQ_VISION_MODEL`). If `ANTHROPIC_API_KEY` is set, Claude is used instead.
- **No key at all still works:** digital PDFs use the built-in parser, scans use in-browser OCR (Tesseract.js) with confidence capped so a person confirms them, and "Ask a question" answers common questions straight from the data. Measured on the six test invoices: 97% of fields correct without any AI.
- **Inside claude.ai** the same page uses the artifact's built-in Claude (6/6 decisions, 100% of fields, measured live).
- **Guard rails:** the function only accepts accounts-payable requests from the app's own page (same-origin check, AP-only system prompt, size limits, per-IP rate limit).
- **Run locally:** `py -m http.server 8765` in this folder serves the app without the function. `npx vercel dev` runs it with the function.
- **Regenerate the test invoices:** `py tools/make_invoices.py`

---

## How it works

| # | Stage | What happens | Why it's there |
|---|---|---|---|
| 1 | Intake | Checks the PDF header, takes a SHA-256 fingerprint, counts pages, and checks for a text layer (≥60 chars = digital, otherwise scanned) | The fingerprint catches the exact same file sent twice. Scans need a different reader. |
| 2 | Extraction | **Claude** reads the text layer, or the page images (vision) for scans, into a fixed JSON schema with a confidence score per field. If Claude isn't available, a rules-based regex parser reads digital PDFs. | Real invoice text comes out with columns scrambled. Claude pairs labels with values; regex is brittle. |
| 3 | Document checks | Required fields; qty × price = amount; lines = subtotal; subtotal + tax = total; date not in the future and not stale | Catches misreads and vendor errors before any matching |
| 4 | Vendor master | Fuzzy name match (or tax ID); active/blocked; **remit-to bank vs master**; bank-change wording; sender domain; tax rate | Bank-detail-change fraud is the costliest AP failure |
| 5 | Duplicate screen | Same file hash; **normalised** invoice number (`INV-AC-07781` → `INVAC7781`); same vendor and amount within 60 days | Duplicates are rarely byte-identical |
| 6 | PO & receipt match | Finds the PO (or **infers** it); line-level price (±2%), qty vs ordered, **qty vs received** (3-way), **cumulative billing to date** vs PO value | Split invoices, partial deliveries, surcharges |
| 7 | Decision | Fixed rules pick the outcome: return > hold > review > approve. Every check that fired is listed. Claude drafts the message to the right person. | The decision has to be auditable, so the LLM never decides |

**The key design choice:** Claude *reads* and *writes*; fixed rules *decide*. Extraction is where the mess is, so AI goes there. The decision has to be repeatable and explainable to an auditor, so it's plain code, and every rule is listed on the "Rules & master data" tab.

## Product features (v2)

| Area | What you can do |
|---|---|
| **Overview** | Value proposition, live KPIs (straight-through rate, $ waiting, clerk time saved), "needs your attention" list, activity feed, one-click sample runs |
| **Process** | Drag in several PDFs at once (batch queue), or "Run all 6 test invoices". A **guided demo** walks through each scenario and says what to watch for. |
| **Workspace** | The run sits beside the **original document**. Hover or click any extracted field and it's **highlighted on the PDF** where it was read. Zoom, page through. |
| **Correct & re-check** | Fix a misread field (or key a scan by hand), save, and checks 3–7 re-run instantly. The audit trail records what changed. |
| **Review queue** | Open / Waiting on vendor / Closed tabs; approve, reject (reason required) or request info; undo. <kbd>J</kbd>/<kbd>K</kbd> to move, <kbd>N</kbd> to write a note. |
| **Reports** | KPIs, first-pass decision mix, value by vendor, **top exception reasons** (where to fix upstream), search/filter/sort, **CSV export** |
| **Vendors & POs** | Vendor cards, PO billed-vs-ordered progress, the posted-invoice ledger |
| **Policy** | Edit tolerances and approval rules, toggle 3-way matching and inferred-PO auto-approval, **simulate the change on past invoices before saving**, then version it. Older runs show "Re-check with current policy". |

## v5: look and feel

Light, quiet ledger styling with navy for actions and colour only for status. The app belongs to Northfield (workspace in the sidebar), greets the signed-in person by name, and shows who did what with avatars in the activity feed and audit trail. Numbers use tabular figures, not code font.

## v3: features modelled on the market leaders

Based on what Ramp, BILL, Stampli and Rossum lead with on their AP product pages:

| Feature | Inspired by | What it does here |
|---|---|---|
| **AI GL coding that learns** | Ramp "agent codes everything", BILL AI coding, Rossum learning from feedback | Every line gets a GL account and department. Sources, in order: a rule learned from a reviewer's correction, then the matched PO line, then a keyword rule, then the vendor default. Change a code and it's remembered for that vendor. Each invoice also shows a **balanced journal-entry preview** (Dr expense/tax, Cr AP). |
| **Sign-in, roles and access** | Ramp approval orchestration and permissions, BILL approval workflows | sign in as Alex (AP clerk), Priya (Controller) or Jordan (CFO); each sees only what their role allows (no Policy/Accuracy for clerks, approve buttons only for approvers): Alex (AP clerk), Priya (Controller), Jordan (CFO). A clerk can't approve exceptions above $10,000; they **escalate**. Every decision records who made it. |
| **Bank-change verification** | Stampli "Finance verifies sensitive changes", BILL vendor validation | On a bank-mismatch hold, a Controller ticks through a **call-back checklist** (the number on file, not the invoice), names who confirmed, and updates the vendor master. The invoice re-checks and passes; the vendor card shows the verified change. |
| **Payments** | Ramp and BILL batch payments, ACH/card/check/wire | Ready-to-pay list with due-date urgency and **early-pay discounts** (Acme 2/10, Delta 1/15), a **cash-going-out forecast** by week, and payment batches with **separation of duties**: whoever prepares a batch can't approve it, and batches over $50,000 need the CFO. Settlement is simulated. |
| **Budgets** | Ramp Budgets | Monthly budget per department; each decision shows its budget impact; the dashboard shows spend vs budget. |
| **Ask a question** | Stampli Billy / Deep Finance, Ramp agents | An assistant drawer that answers questions over live data ("What needs my attention?", "Why is Cobalt on hold?"). Invoice numbers in answers link to the run. |
| **Command palette + briefing** | Modern finance apps | Ctrl/Cmd+K (or /) to search invoices, vendors and POs or run actions. The Overview has a **Today** briefing of what needs you as the current role. |

**Human in the loop:** nothing is ever sent. Exceptions get a draft message, plus **Approve & post / Reject** buttons that require a reason. An override goes into the ledger and is visible on the dashboard.

**Ledger memory:** approved runs are added to the ledger, so the next invoice on the same PO sees what has already been billed. Running the happy path twice gets caught as a duplicate the second time, which makes a good live demo.

## Test inputs (`samples/`, generated by `tools/make_invoices.py`)

| File | Scenario | Expected outcome | What it proves |
|---|---|---|---|
| `01_acme_INV-AC-8830.pdf` | **Happy path.** Clean PDF, explicit PO, 3 lines, 8% tax | Approved | End-to-end 3-way match |
| `02_brightline_BL-2214.pdf` | **Edge 1: split PO + surcharge.** PO-0415 is for 8 loads; 5 were already billed on BL-2201. This bill is for loads 6–8 plus a $450 fuel surcharge that isn't on the PO. | Needs review → buyer | Billing-to-date awareness: the 3 loads are fine, and only the surcharge and the $450 overage are flagged |
| `03_acme_INV-AC-07781.pdf` | **Edge 2: hidden duplicate.** Re-dated copy of the already-paid INV-AC-7781, with an extra leading zero and "Second copy" | On hold (duplicate) | Normalisation catches what an exact-match rule misses |
| `04_scan_0047.pdf` | **Edge 3: scanned, no PO.** Skewed, speckled image with no text layer and no PO number | Approved, with "PO inferred" note | Vision extraction; PO inferred only if one open PO scores ≥85% and beats the next by 30 pts. A second Delta PO exists so the choice is real. |
| `05_cobalt_CCS-2026-1147.pdf` | **Edge 4: bank-change fraud.** Perfect PO match, but "please pay our new account", from a lookalike domain | On hold, verify by call-back | Doesn't approve just because the numbers match |
| `06_pinnacle_print.pdf` | Extra: unknown vendor, no invoice number or date | Returned to vendor | The reject path |

## Assumptions (to reference in the interview)

- Company is "Northfield Manufacturing", paying in USD. Vendor master, POs, goods receipts and prior invoices are a snapshot embedded in the page; in production they'd come from the ERP.
- PO values are pre-tax. Tax is checked against each vendor's expected rate.
- Tolerances: price ±2%; cumulative overage up to the lower of 1% or $50; auto-approve up to $25,000; invoices older than 120 days need sign-off; key fields below 70% confidence go to a person.
- A bank change is never accepted from an invoice. It's verified by phone on the number already in the master.
- Inferring a missing PO and still auto-approving is allowed only when the match is strong and unambiguous. That's a policy choice a client could turn off.
- Runs are saved to the artifact's shared store (signed-in claude.ai viewers). If that isn't available, the page keeps history in the browser. Without Claude, digital PDFs fall back to the regex parser and scans go to a person.

## Limits / what I'd build next

- Email inbox intake (Gmail/Outlook webhook) instead of upload; ERP read/write instead of the embedded snapshot.
- Multi-page and multi-invoice PDFs; currency conversion; credit notes.
- Per-vendor learned layouts and a confidence calibration set; reviewer analytics (which rules cause the most overrides).
- Approval routing by amount and cost centre; an audit export.

---

## 5-minute demo script (talk over the live page)

**Prep:** open the link, go to **Reports → Reset demo data**. If you changed the policy while rehearsing, use **Policy → Restore defaults → Save**. Then go to **Process**. Allow Claude when prompted on the first run. Narrate in your own voice; no slides.

**Shortest version:** click **Guided demo** on the Process page and follow its banner. It runs each invoice in order and tells you what to point at. Use the beats below for the narration.

**v3 power moves (great for the interview):**
- Cobalt bank-change hold: open the account menu (bottom of the sidebar) → **Switch account → Priya Shah**, tick the call-back checklist, enter who confirmed, **Update vendor master & re-check**. It passes, with the audit trail to prove it.
- **Payments**: as Alex, select all and **Create batch**; point out Alex can't approve his own batch; switch to Priya and **Approve & release**, then **Record bank confirmation**. Note the early-pay discount captured.
- On Brightline, change the fuel surcharge GL from 6210 to 6200: "it learns this for next time."
- Press **Ctrl+K** and type "acme"; then **Ask a question**: "What needs my attention today?"

**Strong closing moves (pick one or two if time allows):**
- On the Acme run, hover **Total** in Extracted data and show it highlighted on the PDF: "every number is traceable to where it was read."
- In **Policy**, switch off "Auto-approve when the PO was inferred", click **Simulate**: the scan moves from Approved to Needs review. "A controller can test a rule change on real history before turning it on."
- On Cobalt, click **Correct**, change the bank account to 1196, untick the bank-change box, **Save & re-check**: it flips to Approved, and the audit trail shows who changed what.

**0:00–0:30 · Framing.** "This is PS-1: an AP clerk gets a PDF and has to decide whether to pay it. On the left are my test invoices; you can also drop any PDF. On the right are the seven stages. The key design choice: Claude reads the document, but the decision comes from fixed rules, so every outcome traces back to a specific check."

**0:30–1:30 · Happy path (Acme INV-AC-8830).** Click it. As it runs: "Intake fingerprints the file and finds a text layer. Here's Claude's JSON streaming in. The PDF's text comes out scrambled, so regex alone would struggle, and each field gets a confidence score. Document checks: the arithmetic reconciles. Vendor master: approved, and the bank account matches what's on file. Duplicate screen: clean. PO match: all three lines match on price, ordered and received quantity." Point at the decision card: "Approved, with who gets paid, the account, the date, and why."

**1:30–2:30 · Edge 1: Brightline split PO.** "The PO is for 8 truckloads, and 5 were billed earlier. A naive check would compare this $3,450 bill to the $8,000 PO and pass it. Mine knows what's already been billed: the 3 loads are fine, but there's a $450 fuel surcharge that isn't on the PO, and it pushes total billing over." Show the line table, then the draft note to the buyer, Ravi. "It doesn't reject the bill, because the loads are legitimate. It asks the buyer to decide. Nothing is sent automatically."

**2:30–3:30 · Edge 4: Cobalt bank change.** "This one matches its PO perfectly, so a rules engine that only checks amounts would pay it. But it asks us to pay a new bank account, and the email domain is a lookalike. That's the classic invoice-fraud pattern, so it's a hold, not a review. The next step is to call the vendor on the phone number already in our master, never the contact details on the invoice."

**3:30–4:20 · Edge 3: the scan (or Edge 2: the duplicate if short on time).** "No text layer, so intake routes it to Claude vision. There's no PO number either. It scores this vendor's open POs: one matches the chairs and desks exactly, the other is filing cabinets. It infers the PO, but only because the match is unambiguous, and it flags that on the decision." (Duplicate alternative: "INV-AC-07781 versus the paid INV-AC-7781. Normalising the number catches it, and it's on hold so we don't pay twice.")

**4:20–5:00 · Review queue + dashboard.** Open **Review queue**: "everything that needs a person, with the evidence and a drafted reply." Then **Reports**: "Every run: decision, value, who read it, how long it took. Straight-through rate, and what's waiting on a person. Click any run for the full trace." Optionally, on the Brightline run, type "Buyer approved surcharge" → **Approve & post**, and show it move to approved. Close with: "LLM for the messy part, fixed rules for the decision, a person on every exception."
