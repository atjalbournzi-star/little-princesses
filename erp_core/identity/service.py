# erp_core/identity/service.py
# Isolated Identity, Auth, Audit, and System Settings Domain Service
# Strict Acyclic DAG: ZERO imports from operational modules.
# Architectural Standards: Strictly <= 220 lines per file

from services.pg.pg_auth import get_users_pg, sync_user_to_pg
from services.pg.pg_audit import (
    log_audit_event, get_audit_logs, add_audit_log,
    set_current_user_context, get_active_user_context, resolve_active_user_id,
)
from services.pg.pg_system import (
    get_system_settings, save_system_settings, clear_all_transactional_data,
)
from services.pg.pg_sequences import (
    get_next_sequence_number, get_number_sequences, update_number_sequence,
    fetch_next_sequence, preview_next_sequence, preview_next_sequence_number,
)
from services.pg.pg_backup_service import (
    get_backups_list, get_backup_file_for_export, verify_and_restore_backup,
)
from services.pg.pg_backup import get_backup_status
from erp_core.identity.jwt_keys import get_jwks_document
from services.security.token_auth import (
    generate_auth_token,
    verify_auth_token,
    generate_service_token,
    verify_service_token,
)


class IdentityDomainService:
    """Authoritative facade for Identity, Access Control, Audit, and System Metadata."""

    get_users = staticmethod(get_users_pg)
    sync_user = staticmethod(sync_user_to_pg)

    log_audit_event = staticmethod(log_audit_event)
    get_audit_logs = staticmethod(get_audit_logs)
    add_audit_log = staticmethod(add_audit_log)
    set_current_user_context = staticmethod(set_current_user_context)
    get_active_user_context = staticmethod(get_active_user_context)
    resolve_active_user_id = staticmethod(resolve_active_user_id)

    get_system_settings = staticmethod(get_system_settings)
    save_system_settings = staticmethod(save_system_settings)
    clear_all_transactional_data = staticmethod(clear_all_transactional_data)

    get_next_sequence_number = staticmethod(get_next_sequence_number)
    get_number_sequences = staticmethod(get_number_sequences)
    update_number_sequence = staticmethod(update_number_sequence)
    fetch_next_sequence = staticmethod(fetch_next_sequence)
    preview_next_sequence = staticmethod(preview_next_sequence)
    preview_next_sequence_number = staticmethod(preview_next_sequence_number)

    get_backup_status = staticmethod(get_backup_status)
    get_backups_list = staticmethod(get_backups_list)
    get_backup_file_for_export = staticmethod(get_backup_file_for_export)
    verify_and_restore_backup = staticmethod(verify_and_restore_backup)

    get_jwks_document = staticmethod(get_jwks_document)
    generate_auth_token = staticmethod(generate_auth_token)
    verify_auth_token = staticmethod(verify_auth_token)
    generate_service_token = staticmethod(generate_service_token)
    verify_service_token = staticmethod(verify_service_token)


identity_domain = IdentityDomainService()
