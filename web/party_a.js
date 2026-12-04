// 两家签约主体（甲方）：改公司名、信用代码、默认地址只改这里，下单页与合同页共用
const PARTY_A_DEFAULT = "广州兴趣岛信息科技有限公司";
const PARTY_A_LIST = [
  { name: "广州兴趣岛信息科技有限公司", code: "91440104MA59C33C5N", addr: "广州市天河区奥体南路9号兴创楼二楼203供应链组" },
  { name: "广州普惠优品电子商贸有限公司", code: "91440106MA7LKA4517", addr: "广州市天河区奥体南路9号兴创楼二楼203供应链组" },
];
const PARTY_A_CODES = PARTY_A_LIST.reduce((m, p) => { m[p.name] = p.code; return m; }, {});
const PARTY_A_ADDRS = PARTY_A_LIST.reduce((m, p) => { m[p.name] = p.addr || ""; return m; }, {});

// 甲方默认联系信息（两家主体共用；地址按主体取上面的 addr）
const PARTY_A_INFO_DEFAULT = {
  contact: "简丽冰",
  tel: "15814464431",
  email: "457263395@qq.com",
};
