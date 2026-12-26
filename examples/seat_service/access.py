def may_view(members, tenant, actor):
    return any(
        workspace == tenant and user == actor and active and role in {"owner", "admin"}
        for workspace, user, role, active in members
    )
