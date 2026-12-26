# P9.1 Application Contract Specification

**Source:** [application_contract.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/ui_designer/core/application_contract.py)

- `ApplicationContract` (`extra="forbid"`, Pydantic v2): validates Android `package_name` & `application_id`, unique `screen_id`s, unique `route`s, unique `component_id`s, valid `start_screen_id`, valid `navigation_targets`, valid `navigation_edges`, and deterministic JSON round-trip.
- `to_udc_bundle(design_system)`: synthesizes P1-validated `UniDesignContract`s + `UDCBundle`.
- `build_unimed_application_contract()`: canonical 9-screen UniMed reference application (`Dashboard`, `Medicine Search`, `Inventory`, `Purchase`, `Sales`, `Customers`, `Suppliers`, `Reports`, `Settings`).
