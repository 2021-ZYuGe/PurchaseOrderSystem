# -*- coding: utf-8 -*-
"""对外 JSON 契约（Pydantic）。字段名英文、值保持原样（中文）。

这层是唯一事实来源：/openapi.json 由它生成，前端类型以后从它导出。
"""
from typing import Literal, Optional

from pydantic import BaseModel, Field


class PartyGroup(BaseModel):
    name: str = ''
    contracts: int = 0
    main_date: Optional[str] = None
    latest_sign: Optional[str] = None
    latest_contract: Optional[str] = None
    latest_signed: Optional[str] = None
    start: Optional[str] = None
    end: Optional[str] = None
    pending: bool = False


class PriceSource(BaseModel):
    supplier: str
    contract: str
    signed: str
    price: float


class Product(BaseModel):
    price_sources: list[PriceSource] = Field(default_factory=list)
    suggested_price: Optional[float] = None
    id: str
    name: str
    spec: str = ''
    price_history: list[float] = Field(default_factory=list)
    order_count: int = 0
    image: str = ''
    alt_images: list[str] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)
    suppliers: list[str] = Field(default_factory=list)


class ProductList(BaseModel):
    total: int
    items: list[Product] = Field(default_factory=list)


class SupplierProfile(BaseModel):
    credit_code: str = ''
    contact: str = ''
    tel: str = ''
    email: str = ''
    addr: str = ''
    wechat: str = ''
    legal: str = ''
    bank_name: str = ''
    bank_account: str = ''
    bank_open: str = ''
    last_sign: str = ''
    has_profile: bool = False


class Supplier(BaseModel):
    id: str
    name: str
    phone: str = ''
    product_count: int = 0
    contract_count: int = 0
    history_count: int = 0
    main_contract_date: Optional[str] = None
    latest_sign_date: Optional[str] = None
    latest_sign_contract: Optional[str] = None
    latest_signed_date: Optional[str] = None
    start_date: Optional[str] = None
    expiry_date: Optional[str] = None
    term_source: str = ''
    term_note: str = ''
    pending: bool = False
    parties: list[PartyGroup] = Field(default_factory=list)
    profile: SupplierProfile = Field(default_factory=SupplierProfile)


class SupplierList(BaseModel):
    total: int
    items: list[Supplier] = Field(default_factory=list)


class SupplierProfileUpdate(BaseModel):
    credit_code: Optional[str] = None
    contact: Optional[str] = None
    tel: Optional[str] = None
    email: Optional[str] = None
    addr: Optional[str] = None
    wechat: Optional[str] = None
    legal: Optional[str] = None
    bank_name: Optional[str] = None
    bank_account: Optional[str] = None
    bank_open: Optional[str] = None


class SupplierUpdateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    new_name: Optional[str] = Field(default=None, max_length=300)
    profile: Optional[SupplierProfileUpdate] = None


class SupplierUpdateResult(BaseModel):
    ok: bool = True
    supplier: Supplier
    merged: bool = False
    message: str = ''


class ProductFacets(BaseModel):
    categories: list[str] = Field(default_factory=list)


class ProductUpdateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    spec: str = Field(default='', max_length=500)
    aliases: list[str] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)
    suppliers: list[str] = Field(default_factory=list)
    image: str = ''
    alt_images: list[str] = Field(default_factory=list)


class ProductUpdateResult(BaseModel):
    ok: bool = True
    code: str
    product: Product
    merged: bool = False
    merged_from: Optional[str] = None
    message: str = ''


class ExpiryItem(BaseModel):
    supplier: str
    start: Optional[str] = None
    end: Optional[str] = None
    days_left: Optional[int] = None
    bucket: str
    bucket_label: str
    contract_no: Optional[str] = None
    file: Optional[str] = None
    source: str = ''
    note: str = ''
    pending: bool = False
    latest_sign: Optional[str] = None
    contract_count: int = 0


class ExpiryCounts(BaseModel):
    expired: int = 0
    d3: int = 0
    d7: int = 0
    d30: int = 0
    d90: int = 0
    d180: int = 0
    ok: int = 0
    pending: int = 0
    unknown: int = 0


class ExpiryOverview(BaseModel):
    today: str
    total: int
    counts: ExpiryCounts
    items: list[ExpiryItem] = Field(default_factory=list)


class ContractRecord(BaseModel):
    contract_no: str
    file: str
    supplier: str = ''
    main_date: Optional[str] = None
    sign_dates: list[str] = Field(default_factory=list)
    has_order_sheet: bool = False
    order_sheet_start: Optional[str] = None
    party_a: str = ''
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class ContractList(BaseModel):
    total: int
    items: list[ContractRecord] = Field(default_factory=list)


class SupplierStatus(BaseModel):
    supplier: Supplier
    expiry: Optional[ExpiryItem] = None


class TermRequest(BaseModel):
    supplier: str = Field(min_length=1)
    start_date: Optional[str] = None
    end_date: str = Field(min_length=1)
    note: str = ''


class TermSaved(BaseModel):
    ok: bool = True
    supplier: str
    start_date: Optional[str] = None
    end_date: str
    note: str = ''


class TermDeleted(BaseModel):
    ok: bool = True
    supplier: str


class PendingContract(BaseModel):
    path: str
    root: str


class SyncPending(BaseModel):
    dirs: list[str] = Field(default_factory=list)
    unusable_dirs: list[str] = Field(default_factory=list)
    pending_count: int = 0
    latest_file: Optional[str] = None
    latest_date: Optional[str] = None
    sample: list[str] = Field(default_factory=list)
    checked_at: str = ''
    paths: list[PendingContract] = Field(default_factory=list)
    configured: bool = True
    not_configured: bool = False
    message: str = ''


class Freshness(BaseModel):
    data_updated_at: str = ''
    last_import: str = ''
    contract_records: int = 0
    imported_files: int = 0
    last_signed: Optional[str] = None
    last_main_contract: Optional[str] = None


class SystemInfo(BaseModel):
    service: str = 'backend'
    version: str
    machine: str
    python: str
    contract_sources: int
    data_dir: str = ''
    program_dir: str = ''
    boot_id: str = ''


class PartyA(BaseModel):
    name: str = ''
    credit_code: str = ''
    contact: str = ''
    tel: str = ''
    email: str = ''
    addr: str = ''


class PartyB(PartyA):
    wechat: str = ''
    bank_name: str = ''
    bank_account: str = ''
    bank_open: str = ''


class Sign(BaseModel):
    date: str
    years: str = ''
    place: str = ''


class Terms(BaseModel):
    tax_rate: str = ''
    invoice_type: str = ''
    invoice_days: str = ''
    pay_days: str = ''
    delivery_days: str = ''
    reconcile_days: str = ''
    invalid_order_pct: str = ''
    delivery_addr: str = ''
    order_amount: str = ''
    pay_mode: str = 'p30'


class ContractRequest(BaseModel):
    contract_type: Literal['batch', 'dropship', 'simple'] = 'batch'
    remember: bool = False
    party_a: PartyA = Field(default_factory=PartyA)
    party_b: PartyB = Field(default_factory=PartyB)
    sign: Sign
    terms: Terms = Field(default_factory=Terms)


class GeneratedDocument(BaseModel):
    ok: bool
    name: Optional[str] = None
    path: Optional[str] = None
    url: Optional[str] = None
    todo: list[str] = Field(default_factory=list)


class ContractSourcesState(BaseModel):
    configured: bool = False
    sources: list[str] = Field(default_factory=list)


class ContractSourcesUpdate(BaseModel):
    sources: list[str]


class PickDirectoryRequest(BaseModel):
    initial_path: Optional[str] = None


class PickedDirectory(BaseModel):
    path: Optional[str] = None


class DownloadSettings(BaseModel):
    out_dir: str = ''
    template: str = '合同审批流程'
    keyword: str = '合同'
    scope: str = 'all'
    since: str = ''
    delay: float = 1.0
    limit: int = 0
    codes: str = ''
    refresh: bool = False
    dry_run: bool = False
    remember_url: bool = False
    has_saved_url: bool = False
    saved_url_masked: str = ''


class DownloadStartRequest(BaseModel):
    url: Optional[str] = None
    remember_url: Optional[bool] = None
    out_dir: Optional[str] = None
    template: Optional[str] = None
    keyword: Optional[str] = None
    scope: Optional[Literal['all', 'active', 'done', 'paid']] = None
    since: Optional[str] = None
    delay: Optional[float] = None
    limit: Optional[int] = None
    codes: Optional[str] = None
    refresh: Optional[bool] = None
    dry_run: Optional[bool] = None


class DownloadFailedItem(BaseModel):
    code: str = ''
    file_name: str = ''
    error: str = ''


class DownloadResult(BaseModel):
    dry_run: bool = False
    downloaded: int = 0
    skipped_existing: int = 0
    failed: int = 0
    failed_items: list[DownloadFailedItem] = Field(default_factory=list)
    failed_codes: list[str] = Field(default_factory=list)
    no_attachment: int = 0
    keyword_skipped: int = 0
    targets: int = 0
    stopped: bool = False


class DownloadStatus(BaseModel):
    state: str = 'idle'
    stage: str = 'idle'
    stage_label: str = ''
    percent: int = 0
    indeterminate: bool = False
    detail_done: int = 0
    detail_total: int = 0
    file_done: int = 0
    file_total: int = 0
    downloaded: int = 0
    skipped_existing: int = 0
    failed: int = 0
    no_attachment: int = 0
    keyword_skipped: int = 0
    eta_seconds: Optional[int] = None
    logs: list[str] = Field(default_factory=list)
    result: Optional[DownloadResult] = None
    import_state: str = 'idle'
    import_message: str = ''
    error: str = ''
    out_dir: str = ''
    started_at: str = ''
    finished_at: str = ''
    message: str = ''
