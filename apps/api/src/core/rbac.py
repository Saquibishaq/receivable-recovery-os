from enum import StrEnum


class Role(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    FINANCE_MANAGER = "finance_manager"
    OPERATOR = "operator"
    VIEWER = "viewer"


class Permission(StrEnum):
    VIEW_FINANCIALS = "view_financials"
    EDIT_INVOICE = "edit_invoice"
    UPLOAD_DOCUMENTS = "upload_documents"
    REVIEW_EXTRACTION = "review_extraction"
    LINK_EVIDENCE = "link_evidence"
    DRAFT_FOLLOWUP = "draft_followup"
    APPROVE_FOLLOWUP = "approve_followup"
    SEND_FOLLOWUP = "send_followup"
    EXPORT_PACK = "export_pack"
    MANAGE_USERS = "manage_users"
    MANAGE_SETTINGS = "manage_settings"
    MANAGE_INTEGRATIONS = "manage_integrations"
    VIEW_AUDIT_LOG = "view_audit_log"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.OWNER: frozenset(Permission),
    Role.ADMIN: frozenset(Permission) - {Permission.MANAGE_INTEGRATIONS},
    Role.FINANCE_MANAGER: frozenset(
        {
            Permission.VIEW_FINANCIALS,
            Permission.EDIT_INVOICE,
            Permission.UPLOAD_DOCUMENTS,
            Permission.REVIEW_EXTRACTION,
            Permission.LINK_EVIDENCE,
            Permission.DRAFT_FOLLOWUP,
            Permission.APPROVE_FOLLOWUP,
            Permission.SEND_FOLLOWUP,
            Permission.EXPORT_PACK,
            Permission.VIEW_AUDIT_LOG,
        }
    ),
    Role.OPERATOR: frozenset(
        {
            Permission.VIEW_FINANCIALS,
            Permission.UPLOAD_DOCUMENTS,
            Permission.REVIEW_EXTRACTION,
            Permission.LINK_EVIDENCE,
            Permission.DRAFT_FOLLOWUP,
        }
    ),
    Role.VIEWER: frozenset(
        {
            Permission.VIEW_FINANCIALS,
            Permission.VIEW_AUDIT_LOG,
        }
    ),
}


def has_permission(role: str, permission: Permission) -> bool:
    try:
        parsed = Role(role)
    except ValueError:
        return False
    return permission in ROLE_PERMISSIONS[parsed]
