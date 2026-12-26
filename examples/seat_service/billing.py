def units(members, tenant):
    return len({
        user
        for workspace, user, role, active in members
        if workspace == tenant and active and role in {"admin", "owner", "member"}
    })
