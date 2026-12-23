# caveauAI Connect (Frappe app)

Three tools for Frappe Flow, the AI chat built into Frappe v16.60 and later. A Desk Flow Agent attaches
them; each runs as the person chatting, with that person's permissions.

| Tool | What it does | Asks first |
|---|---|---|
| `caveauai_search` | Searches the company's caveauAI knowledge base and returns cited passages | no (read-only) |
| `caveauai_compliance_check` | Checks policy text against a regulation's obligations in caveauAI; name the regulation (for example GDPR), and if several match it lists them to pick from | no (read-only) |
| `caveauai_propose_reminder` | Asks caveauAI Loops to propose a payment reminder for one Sales Invoice | yes |

`caveauai_propose_reminder` never sends anything. caveauAI re-reads the invoice from this ERPNext site
with the workspace's own Loops login, applies the workspace's reminder rules and stores a proposal. A
person approves or rejects it on the caveauAI Loops page (`/app/loops`).

## Setup

1. Install (needs only `frappe` v16.60 or later, which has Flow):

   ```bash
   bench get-app https://github.com/bluenotelogic/caveauai_connect
   bench --site <site> install-app caveauai_connect
   ```

2. Open **caveauAI Settings**: tick Enabled, set the caveauAI address (https only), paste a caveauAI key,
   and list the roles that may use the tools (one per line).
3. The caveauAI key needs the scopes `search` and `read`; `caveauai_propose_reminder` also needs `loops`,
   and the workspace must have caveauAI Loops connected to this ERPNext site.
4. Create a Flow Agent in the desk and attach the three tools.

## Getting a caveauAI key

In caveauAI, an owner or admin opens **Loops** (`/app/loops`) and uses the panel **Use caveauAI from
ERPNext's AI chat**. It creates a key limited to `search`, `read` and `loops`, valid for one year, shows it
once, and shows the caveauAI address to put in caveauAI Settings. On a plan with read-only keys, the key can
search but cannot check compliance or ask for proposals. Revoke a key in the same panel.

The key is stored in a Password field, read per call, and never logged or returned to the model.

Browsers often fill a saved login password into that Password field. Clear it before you paste the key:
a caveauAI key starts with `mcp_` and is 52 characters long, and caveauAI Settings refuses anything else.

## Tests

`python3 -I -B tests/harness.py .` loads the real modules against small fakes of `frappe`, `frappe.flow`
and `requests` (no bench, no network). CI runs it on Python 3.10 to 3.12.

## Licence and trademarks

License: MIT. Copyright (c) 2026 Blue Note Logic Inc.

Works with the Frappe Framework (MIT) and ERPNext (GPL-3.0). Frappe and ERPNext are trademarks of Frappe Technologies
Pvt. Ltd. caveauAI Connect is made by Blue Note Logic Inc and is not affiliated with or endorsed by Frappe Technologies.
