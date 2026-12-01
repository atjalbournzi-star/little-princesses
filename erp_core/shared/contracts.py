# erp_core/shared/contracts.py
# Explicit Inter-Module Service Contracts (Same-Cursor ACID Enforcement)
# Architectural Standards: Strictly <= 220 lines per file

from typing import Protocol, Any, Sequence, Optional
from decimal import Decimal


class AccountingPostingContract(Protocol):
    """Contract operational domains use to post balanced journal entries within the SAME ACID cursor."""

    def resolve_account_id(self, cur: Any, code_or_id: str, fallback: Optional[str] = None) -> Optional[str]:
        ...

    def post_journal_entry(
        self,
        cur: Any,
        *,
        entry_id: Optional[str],
        entry_no: str,
        entry_date: str,
        description: str,
        lines: Sequence[tuple],
        ref_type: str,
        ref_id: str,
        currency: str = 'YER',
        exchange_rate: Decimal = Decimal('1'),
        notes: str = '',
        created_by: str = 'system',
        status: str = 'Posted',
    ) -> str:
        ...

    def recalculate_group_balances(self, cur: Any) -> None:
        ...


class SequenceContract(Protocol):
    """Contract for atomic document sequence generation using the active transaction cursor."""

    def next_number(
        self,
        cur: Any,
        sequence_key: str,
        fallback_prefix: Optional[str] = None,
        fallback_padding: int = 4,
    ) -> str:
        ...


class MediaStorageContract(Protocol):
    """Contract for storing and resolving media assets (Expand -> Dual-Read -> Backfill -> Contract)."""

    def upload_base64(self, data_uri: str, folder: str, entity_id: str) -> dict:
        ...

    def resolve_url(self, image_url: Optional[str], image_data: Optional[str] = None) -> str:
        ...
