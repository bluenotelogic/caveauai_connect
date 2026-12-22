import frappe
from frappe import _
from frappe.model.document import Document

from caveauai_connect.client import base_url_problem, key_problem, parse_roles


class caveauAISettings(Document):
    def validate(self):
        problem = key_problem(self.token)
        if problem:
            frappe.throw(_(problem))
        if self.token and set(self.token.strip()) != {"*"}:
            self.token = self.token.strip()
        if self.base_url:
            self.base_url = self.base_url.strip().rstrip("/")
            problem = base_url_problem(self.base_url)
            if problem:
                frappe.throw(_(problem))
        roles = parse_roles(self.allowed_roles)
        unknown = [r for r in roles if not frappe.db.exists("Role", r)]
        if unknown:
            frappe.throw(_("Unknown role(s): {0}").format(", ".join(unknown)))
        self.allowed_roles = "\n".join(roles)
        if self.enabled and not (self.base_url and roles):
            frappe.throw(_("Set the caveauAI address and at least one allowed role before enabling."))
