# Administrator Guide

1. **Organizations**: Platform Super Admins can create and manage isolated organizations on **Organizations**.
2. **Projects (Zero-Code Provisioning)**: Create a new project under **Projects**. Every new project automatically receives 9 default pipeline stages, default lead sources, and a unique `public_key` for web lead capture.
3. **Custom Fields & Versioning**: Under **Projects → Configure → Custom Fields**, define Text, Number, Date, Boolean, Single Select, Multi-Select, URL, or Document Reference fields. Updating a field increments its version without altering historical lead values.
4. **Assignment Engine**: Configure `Manual`, `Round Robin` (concurrency-safe across active & available team members), or `Auto Default Owner` per project.
5. **Users & RBAC**: Create users under **Users & Roles** and assign organization and project roles (`Organization Admin`, `Project Admin`, `Sales Manager`, `Sales Executive`, `Marketing Manager`, `Client Viewer`).
6. **Integrations & Public Forms**: Share `/forms/{public_key}` or configure webhook connectors under **Integrations**. Connectors without credentials display `Awaiting Configuration`.
