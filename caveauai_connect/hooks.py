app_name = "caveauai_connect"
app_title = "caveauAI Connect"
app_publisher = "Blue Note Logic Inc"
app_description = "caveauAI tools for Frappe Flow: cited search, compliance checks and caveauAI Loops proposals."
app_email = "ops@bluenotelogic.com"
app_license = "MIT"
required_apps = ["frappe"]

# Frappe Flow writes each listed @tool as a locked "Imported" Flow Tool after install and migrate.
# A Desk Flow Agent attaches them; the model calls them caveauai_connect__<name>.
flow_tools = [
    "caveauai_connect.tools.caveauai_search",
    "caveauai_connect.tools.caveauai_compliance_check",
    "caveauai_connect.tools.caveauai_propose_reminder",
]
