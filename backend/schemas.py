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


class Product(BaseModel):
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


class SupplierList(BaseModel):
    total: int
    items: list[Supplier] = Field(default_factory=list)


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
