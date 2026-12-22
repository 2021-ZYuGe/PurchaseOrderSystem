<template>
  <div ref="pageRef" class="overview-page">
    <div ref="headRef" class="ov-sticky-head">
      <div class="page-head">
        <div>
          <div class="page-title">数据总览</div>
          <div class="page-sub">查看供应商、产品库与合同台账。供应商和产品可编辑，保存前会确认一次；合同台账只读。</div>
        </div>
      </div>
      <div class="ov-tabbar" role="tablist" aria-label="数据总览标签">
        <button
          v-for="tab in tabItems"
          :key="tab.key"
          type="button"
          role="tab"
          class="ov-tab"
          :class="{ active: activeTab === tab.key }"
          :aria-selected="activeTab === tab.key"
          @click="selectTab(tab.key)"
        >{{ tab.label }}</button>
      </div>

      <div v-show="activeTab === 'suppliers'" class="toolbar">
        <el-input v-model="supplierQuery" placeholder="搜索供应商名称…" clearable class="search-input" />
        <el-radio-group v-model="supplierFilter">
          <el-radio-button value="all">全部</el-radio-button>
          <el-radio-button value="with">有合同</el-radio-button>
          <el-radio-button value="zero">0 合同</el-radio-button>
        </el-radio-group>
        <span class="hint">共 {{ filteredSuppliers.length }} 家；「下单页不显示」表示该名称被下单页下拉的过滤规则挡住。</span>
      </div>
      <div v-show="activeTab === 'products'" class="toolbar">
        <el-input
          v-model="productQuery"
          placeholder="搜索产品名称 / 规格 / 别名…"
          clearable
          maxlength="50"
          class="search-input"
          @clear="onProductFilterChange"
          @keyup.enter="onProductFilterChange"
        />
        <el-select
          v-model="productSupplierFilter"
          placeholder="全部供应商"
          clearable
          filterable
          class="filter-select"
          @change="onProductFilterChange"
        >
          <el-option v-for="s in supplierNames" :key="s" :label="s" :value="s" />
        </el-select>
        <el-select
          v-model="productCategoryFilter"
          placeholder="全部分类"
          clearable
          filterable
          class="filter-select"
          @change="onProductFilterChange"
        >
          <el-option v-for="c in productCategories" :key="c" :label="c" :value="c" />
        </el-select>
        <el-button @click="onProductFilterChange">查询</el-button>
      </div>
      <div v-show="activeTab === 'contracts'" class="toolbar">
        <el-input
          v-model="contractQuery"
          placeholder="搜索合同号 / 文件名 / 供应商…"
          clearable
          maxlength="50"
          class="search-input"
          @clear="onContractFilterChange"
          @keyup.enter="onContractFilterChange"
        />
        <el-select
          v-model="contractSupplierFilter"
          placeholder="全部供应商"
          clearable
          filterable
          class="filter-select"
          @change="onContractFilterChange"
        >
          <el-option v-for="s in supplierNames" :key="s" :label="s" :value="s" />
        </el-select>
        <el-button @click="onContractFilterChange">查询</el-button>
        <span class="hint">只读台账；点行左侧箭头展开完整字段。</span>
      </div>
    </div>

    <div class="ov-panes">
      <!-- 供应商 -->
      <section v-show="activeTab === 'suppliers'" id="pane-suppliers" class="ov-pane">
        <el-table
          :data="pagedSuppliers"
          v-loading="suppliersLoading"
          size="small"
          class="ov-table clickable-rows"
          @row-click="onSupplierRowClick"
        >
          <el-table-column label="供应商名称" min-width="280">
            <template #default="{ row }">
              <span class="name-text">{{ row.name }}</span>
              <span v-if="(row.contract_count || 0) === 0" class="tag tag-zero">0 合同</span>
              <span v-if="!isCompanyName(row.name)" class="tag tag-hidden">下单页不显示</span>
            </template>
          </el-table-column>
          <el-table-column label="电话" width="140">
            <template #default="{ row }">{{ supplierPhone(row) || '—' }}</template>
          </el-table-column>
          <el-table-column label="产品数" width="80" align="right">
            <template #default="{ row }">{{ row.product_count ?? 0 }}</template>
          </el-table-column>
          <el-table-column label="合同数" width="80" align="right">
            <template #default="{ row }">{{ row.contract_count ?? 0 }}</template>
          </el-table-column>
          <el-table-column label="最近签约" width="110">
            <template #default="{ row }">{{ row.latest_sign_date || '—' }}</template>
          </el-table-column>
          <el-table-column label="合同到期" width="110">
            <template #default="{ row }">{{ row.expiry_date || '—' }}</template>
          </el-table-column>
          <el-table-column label="操作" width="90" align="center">
            <template #default="{ row }">
              <el-button link type="primary" @click.stop="editSupplierRow(row)">编辑</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-empty
          v-if="!suppliersLoading && !filteredSuppliers.length"
          description="没有符合条件的供应商"
          :image-size="70"
        />
        <div v-if="filteredSuppliers.length" class="pager">
          <span class="pager-total">共 {{ filteredSuppliers.length }} 家</span>
          <el-pagination
            v-model:current-page="supplierPage"
            background
            :layout="pagerLayout(filteredSuppliers.length, SUPPLIER_PAGE_SIZE)"
            :total="filteredSuppliers.length"
            :page-size="SUPPLIER_PAGE_SIZE"
          />
        </div>
      </section>

      <!-- 产品库 -->
      <section v-show="activeTab === 'products'" id="pane-products" class="ov-pane">
        <el-table
          :data="products"
          v-loading="productLoading"
          size="small"
          class="ov-table clickable-rows"
          @row-click="onProductRowClick"
        >
          <el-table-column label="图片" width="66">
            <template #default="{ row }">
              <img v-if="row.image" :src="imageSrc(row.image)" class="thumb" alt="" />
              <span v-else class="hint">—</span>
            </template>
          </el-table-column>
          <el-table-column label="产品名称" min-width="190">
            <template #default="{ row }"><span class="name-text">{{ row.name }}</span></template>
          </el-table-column>
          <el-table-column label="规格" min-width="110">
            <template #default="{ row }">{{ row.spec || '—' }}</template>
          </el-table-column>
          <el-table-column label="供应商" min-width="190">
            <template #default="{ row }">
              <span class="ellipsis" :title="(row.suppliers || []).join('、')">
                {{ (row.suppliers || []).join('、') || '—' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="分类" min-width="90">
            <template #default="{ row }">
              <span class="ellipsis" :title="(row.categories || []).join('、')">
                {{ (row.categories || []).join('、') || '—' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="别名" min-width="110">
            <template #default="{ row }">
              <span class="ellipsis" :title="(row.aliases || []).join('、')">
                {{ (row.aliases || []).join('、') || '—' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="下单次数" width="82" align="right">
            <template #default="{ row }">{{ row.order_count ?? 0 }}</template>
          </el-table-column>
          <el-table-column label="历史单价" min-width="150">
            <template #default="{ row }">{{ priceHistoryText(row) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="90" align="center">
            <template #default="{ row }">
              <el-button link type="primary" @click.stop="editProductRow(row)">编辑</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-empty
          v-if="!productLoading && !products.length"
          description="没有符合条件的产品"
          :image-size="70"
        />
        <div v-if="productTotal" class="pager">
          <span class="pager-total">共 {{ productTotal }} 项</span>
          <el-pagination
            v-model:current-page="productPage"
            background
            :layout="pagerLayout(productTotal, PRODUCT_PAGE_SIZE)"
            :total="productTotal"
            :page-size="PRODUCT_PAGE_SIZE"
            @current-change="loadProducts"
          />
        </div>
      </section>

      <!-- 合同台账 -->
      <section v-show="activeTab === 'contracts'" id="pane-contracts" class="ov-pane">
        <el-table :data="contracts" v-loading="contractLoading" size="small" class="ov-table">
          <el-table-column type="expand">
            <template #default="{ row }">
              <div class="contract-detail">
                <div><span class="lbl">文件名：</span>{{ row.file || '—' }}</div>
                <div><span class="lbl">甲方：</span>{{ row.party_a || '（未识别）' }}</div>
                <div><span class="lbl">主合同日期：</span>{{ row.main_date || '—' }}</div>
                <div><span class="lbl">全部签署日期：</span>{{ (row.sign_dates || []).join('、') || '—' }}</div>
                <div><span class="lbl">合同期限：</span>{{ termText(row) }}</div>
                <div>
                  <span class="lbl">有订购清单：</span>{{ row.has_order_sheet ? '是' : '否' }}；
                  <span class="lbl">订购清单起始段：</span>{{ row.order_sheet_start ?? '—' }}
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="合同号" width="120">
            <template #default="{ row }">{{ row.contract_no || '—' }}</template>
          </el-table-column>
          <el-table-column label="文件名" min-width="250">
            <template #default="{ row }">
              <span class="ellipsis" :title="row.file">{{ row.file || '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="供应商" min-width="190">
            <template #default="{ row }">
              <span v-if="row.supplier">{{ row.supplier }}</span>
              <span v-else class="hint">（未识别）</span>
            </template>
          </el-table-column>
          <el-table-column label="主合同日期" width="105">
            <template #default="{ row }">{{ row.main_date || '—' }}</template>
          </el-table-column>
          <el-table-column label="签署日期" width="150">
            <template #default="{ row }">{{ (row.sign_dates || []).join('、') || '—' }}</template>
          </el-table-column>
          <el-table-column label="合同期限" width="195">
            <template #default="{ row }">{{ termText(row) }}</template>
          </el-table-column>
          <el-table-column label="有订购清单" width="92" align="center">
            <template #default="{ row }">{{ row.has_order_sheet ? '是' : '否' }}</template>
          </el-table-column>
        </el-table>
        <el-empty
          v-if="!contractLoading && !contracts.length"
          description="没有符合条件的合同"
          :image-size="70"
        />
        <div v-if="contractTotal" class="pager">
          <span class="pager-total">共 {{ contractTotal }} 份</span>
          <el-pagination
            v-model:current-page="contractPage"
            background
            :layout="pagerLayout(contractTotal, CONTRACT_PAGE_SIZE)"
            :total="contractTotal"
            :page-size="CONTRACT_PAGE_SIZE"
            @current-change="loadContracts"
          />
        </div>
      </section>
    </div>

    <!-- 供应商详情 / 编辑 -->
    <el-drawer
      v-model="supplierDrawer"
      :title="supplierEditMode ? '编辑供应商' : '供应商详情'"
      size="540px"
      append-to-body
      destroy-on-close
    >
      <template v-if="supplierDetail">
        <template v-if="!supplierEditMode">
          <div class="drawer-name">
            {{ supplierDetail.name }}
            <span v-if="(supplierDetail.contract_count || 0) === 0" class="tag tag-zero">0 合同</span>
            <span v-if="!isCompanyName(supplierDetail.name)" class="tag tag-hidden">下单页不显示</span>
          </div>
          <el-descriptions :column="2" border size="small" class="desc">
            <el-descriptions-item label="产品数">{{ supplierDetail.product_count ?? 0 }}</el-descriptions-item>
            <el-descriptions-item label="合同数">{{ supplierDetail.contract_count ?? 0 }}</el-descriptions-item>
            <el-descriptions-item label="最近签约">{{ supplierDetail.latest_sign_date || '—' }}</el-descriptions-item>
            <el-descriptions-item label="合同到期">{{ supplierDetail.expiry_date || '—' }}</el-descriptions-item>
          </el-descriptions>
          <div class="drawer-sec">
            档案信息
            <span v-if="!supplierDetail.profile?.has_profile" class="hint">（尚无档案，编辑保存后自动建立）</span>
          </div>
          <el-descriptions :column="1" border size="small" class="desc">
            <el-descriptions-item v-for="f in PROFILE_FIELDS" :key="f.key" :label="f.label">
              {{ supplierProfileValue(supplierDetail, f.key) || '—' }}
            </el-descriptions-item>
          </el-descriptions>
          <div class="drawer-foot">
            <el-button @click="goTabWithSupplier('contracts', supplierDetail.name)">查看该供应商合同</el-button>
            <el-button @click="goTabWithSupplier('products', supplierDetail.name)">查看该供应商产品</el-button>
            <el-button type="primary" @click="supplierEditMode = true">编辑</el-button>
          </div>
        </template>
        <template v-else>
          <el-form label-width="130px" class="drawer-form" @submit.prevent>
            <el-form-item label="供应商名称" required>
              <el-input v-model="supplierForm.name" maxlength="200" placeholder="公司全称" />
            </el-form-item>
            <el-form-item v-for="f in PROFILE_FIELDS" :key="f.key" :label="f.label">
              <el-input v-model="supplierForm[f.key]" maxlength="500" />
            </el-form-item>
          </el-form>
          <div class="hint">名称改成已有供应商时会合并到对方（保存前会确认并展示双方情况）。</div>
          <div class="drawer-foot">
            <el-button @click="cancelSupplierEdit">取消编辑</el-button>
            <el-button type="primary" :loading="supplierSaving" @click="requestSupplierSave">保存</el-button>
          </div>
        </template>
      </template>
    </el-drawer>

    <!-- 产品详情 / 编辑 -->
    <el-drawer
      v-model="productDrawer"
      :title="productEditMode ? '编辑产品' : '产品详情'"
      size="660px"
      append-to-body
      destroy-on-close
    >
      <template v-if="productDetail">
        <template v-if="!productEditMode">
          <div class="product-head">
            <img v-if="productDetail.image" :src="imageSrc(productDetail.image)" class="detail-img" alt="" />
            <div>
              <div class="drawer-name">{{ productDetail.name }}</div>
              <div class="hint">
                编号 {{ productDetail.id }} · 规格 {{ productDetail.spec || '—' }} · 下单次数 {{ productDetail.order_count ?? 0 }}
              </div>
              <div class="hint">历史单价：{{ priceHistoryText(productDetail) }}</div>
            </div>
          </div>
          <el-descriptions :column="1" border size="small" class="desc">
            <el-descriptions-item label="供应商">{{ (productDetail.suppliers || []).join('、') || '—' }}</el-descriptions-item>
            <el-descriptions-item label="分类">{{ (productDetail.categories || []).join('、') || '—' }}</el-descriptions-item>
            <el-descriptions-item label="别名">{{ (productDetail.aliases || []).join('、') || '—' }}</el-descriptions-item>
            <el-descriptions-item label="备选图">{{ (productDetail.alt_images || []).join('、') || '—' }}</el-descriptions-item>
          </el-descriptions>
          <div class="drawer-foot">
            <el-button type="primary" @click="startProductEdit">编辑</el-button>
          </div>
        </template>
        <template v-else>
          <el-form label-width="96px" class="drawer-form" @submit.prevent>
            <el-form-item label="产品名称" required>
              <el-input v-model="productForm.name" maxlength="200" />
            </el-form-item>
            <el-form-item label="规格">
              <el-input v-model="productForm.spec" maxlength="300" />
            </el-form-item>
            <el-form-item label="别名">
              <el-select
                v-model="productForm.aliases"
                multiple
                filterable
                allow-create
                default-first-option
                placeholder="输入后回车添加"
                class="full"
              >
                <el-option v-for="a in productAliasOptions" :key="a" :label="a" :value="a" />
              </el-select>
            </el-form-item>
            <el-form-item label="分类">
              <el-select
                v-model="productForm.categories"
                multiple
                filterable
                allow-create
                default-first-option
                placeholder="输入后回车添加"
                class="full"
              >
                <el-option v-for="c in productCategories" :key="c" :label="c" :value="c" />
              </el-select>
            </el-form-item>
            <el-form-item label="供应商归属">
              <el-select
                v-model="productForm.suppliers"
                multiple
                filterable
                placeholder="选择供应商"
                class="full"
              >
                <el-option v-for="s in supplierNames" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
            <el-form-item label="图片">
              <div v-if="productEditImages.length" class="img-grid">
                <div
                  v-for="img in productEditImages"
                  :key="img"
                  class="img-card"
                  :class="{ primary: img === productForm.image }"
                >
                  <img :src="imageSrc(img)" alt="" />
                  <div class="img-actions">
                    <span v-if="img === productForm.image" class="tag tag-primary">主图</span>
                    <template v-else>
                      <span v-if="productForm.altImages.includes(img)" class="tag">备选</span>
                      <span v-else class="tag tag-zero">已移除</span>
                      <el-button link type="primary" size="small" @click="setProductPrimary(img)">设为主图</el-button>
                      <el-button
                        v-if="productForm.altImages.includes(img)"
                        link
                        type="danger"
                        size="small"
                        @click="removeProductAlt(img)"
                      >移除备选</el-button>
                      <el-button v-else link type="primary" size="small" @click="addProductAlt(img)">设为备选</el-button>
                    </template>
                  </div>
                </div>
              </div>
              <span v-else class="hint">该产品暂无图片（本轮仅支持在已有图片间切换，不提供上传）</span>
            </el-form-item>
          </el-form>
          <div class="hint">历史单价与下单次数由导入数据统计，不在此修改；图片只能在已有主图 / 备选图之间切换，不会删除图片文件。</div>
          <div class="drawer-foot">
            <el-button @click="cancelProductEdit">取消编辑</el-button>
            <el-button type="primary" :loading="productSaving" @click="requestProductSave">保存</el-button>
          </div>
        </template>
      </template>
    </el-drawer>

    <!-- 供应商修改确认 -->
    <el-dialog v-model="supplierConfirmVisible" title="确认修改供应商" width="620px" append-to-body>
      <div v-if="supplierConfirmData" class="confirm-body">
        <div class="confirm-title">将要修改：{{ supplierConfirmData.original.name }}</div>
        <el-table :data="supplierConfirmData.changes" size="small" border class="changes-table">
          <el-table-column prop="label" label="字段" width="130" />
          <el-table-column label="原值">
            <template #default="{ row }"><span class="old-val">{{ row.old || '（空）' }}</span></template>
          </el-table-column>
          <el-table-column label="新值">
            <template #default="{ row }"><span class="new-val">{{ row.next || '（空）' }}</span></template>
          </el-table-column>
        </el-table>
        <template v-if="supplierConfirmData.target">
          <div class="warn-box">
            <div class="warn-title">
              目标名称已存在：将把「{{ supplierConfirmData.original.name }}」合并到「{{ supplierConfirmData.target.name }}」
            </div>
            <div>
              「{{ supplierConfirmData.original.name }}」：合同 {{ supplierConfirmData.original.contract_count ?? 0 }} 份、
              产品 {{ supplierConfirmData.original.product_count ?? 0 }} 个{{ supplierConfirmData.original.profile?.has_profile ? '、已建档' : '' }}；
              「{{ supplierConfirmData.target.name }}」：合同 {{ supplierConfirmData.target.contract_count ?? 0 }} 份、
              产品 {{ supplierConfirmData.target.product_count ?? 0 }} 个{{ supplierConfirmData.target.profile?.has_profile ? '、已建档' : '' }}。
            </div>
            <ul>
              <li>合同、历史订单、产品供应商归属、手工期限都会改到「{{ supplierConfirmData.target.name }}」名下，原供应商名称会被删除。</li>
              <li>档案：目标已有档案时只补全空字段，不覆盖已有内容；本次填写的档案改动会保存到合并后的供应商。</li>
              <li>旧名「{{ supplierConfirmData.original.name }}」以后若出现在新导入的合同里，不会自动归并。</li>
            </ul>
          </div>
        </template>
        <template v-else-if="supplierConfirmData.original.name !== supplierConfirmData.newName">
          <div class="info-box">
            <div>
              将全链路改名为「{{ supplierConfirmData.newName }}」：同步更新供应商表、合同台账（{{ supplierConfirmData.original.contract_count ?? 0 }} 份）、
              历史订单、产品供应商归属（{{ supplierConfirmData.original.product_count ?? 0 }} 个）、档案、手工期限与 3 个历史 JSON，并重建网页缓存。
            </div>
            <div class="warn-text">旧名「{{ supplierConfirmData.original.name }}」以后若出现在新导入的合同里，不会自动归并。</div>
          </div>
        </template>
        <div class="confirm-tip">保存前会自动备份数据库；确认后才会写入。</div>
      </div>
      <template #footer>
        <el-button @click="supplierConfirmVisible = false">取消</el-button>
        <el-button type="primary" :loading="supplierSaving" @click="confirmSupplierSave">确认修改</el-button>
      </template>
    </el-dialog>

    <!-- 产品修改确认 -->
    <el-dialog v-model="productConfirmVisible" title="确认修改产品" width="660px" append-to-body>
      <div v-if="productConfirmData" class="confirm-body">
        <div class="confirm-title">
          将要修改：{{ productConfirmData.original.name }}{{ productConfirmData.original.spec ? ' / ' + productConfirmData.original.spec : '' }}
        </div>
        <el-table :data="productConfirmData.changes" size="small" border class="changes-table">
          <el-table-column prop="label" label="字段" width="110" />
          <el-table-column label="原值">
            <template #default="{ row }"><span class="old-val">{{ row.old || '（空）' }}</span></template>
          </el-table-column>
          <el-table-column label="新值">
            <template #default="{ row }"><span class="new-val">{{ row.next || '（空）' }}</span></template>
          </el-table-column>
        </el-table>
        <template v-if="productConfirmData.target">
          <div class="warn-box">
            <div class="warn-title">
              目标「名称 + 规格」已存在：将合并到「{{ productConfirmData.target.name }}{{ productConfirmData.target.spec ? ' / ' + productConfirmData.target.spec : '' }}」
            </div>
            <div>
              当前产品：下单 {{ productConfirmData.original.order_count ?? 0 }} 次、历史价 {{ priceHistoryText(productConfirmData.original) }}、供应商 {{ (productConfirmData.original.suppliers || []).length }} 家；<br />
              目标产品（{{ productConfirmData.target.id }}）：下单 {{ productConfirmData.target.order_count ?? 0 }} 次、历史价 {{ priceHistoryText(productConfirmData.target) }}、供应商 {{ (productConfirmData.target.suppliers || []).length }} 家。
            </div>
            <ul>
              <li>下单次数相加；历史单价、供应商、别名、分类取并集去重；图片保留为备选；原产品会被删除。</li>
              <li>
                历史合同价格明细会改到目标产品名下{{ productConfirmData.original.name !== productConfirmData.target.name ? '，当前产品名会自动加入目标产品别名' : '' }}。
              </li>
              <li>旧名以后若出现在新导入的合同里，不会自动归并。</li>
            </ul>
          </div>
        </template>
        <template v-else-if="productConfirmData.renamed">
          <div class="info-box">
            <div>
              名称 / 规格变化将同步更新合同价格明细与历史订购明细，避免历史单价匹配不到。{{ productConfirmData.original.name !== productConfirmData.newName ? '当前产品名称会自动加入别名。' : '' }}
            </div>
            <div class="warn-text">旧名以后若出现在新导入的合同里，不会自动归并。</div>
          </div>
        </template>
        <div class="confirm-tip">保存前会自动备份数据库；确认后才会写入。</div>
      </div>
      <template #footer>
        <el-button @click="productConfirmVisible = false">取消</el-button>
        <el-button type="primary" :loading="productSaving" @click="confirmProductSave">确认修改</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import {
  fetchContracts,
  fetchProductFacets,
  fetchProductsPage,
  fetchSuppliers,
  matchProduct,
  updateProduct,
  updateSupplier,
  type ContractRecord,
  type Product,
  type ProductUpdateRequest,
  type Supplier,
  type SupplierUpdateRequest,
} from '../api/client'
import { refreshAllStatus } from '../composables/useSystem'
import { isCompanyName } from '../order/suppliers'

type TabKey = 'suppliers' | 'products' | 'contracts'
type SupplierFilter = 'all' | 'with' | 'zero'
type ChangeRow = { label: string; old: string; next: string }

const SUPPLIER_PAGE_SIZE = 50
const PRODUCT_PAGE_SIZE = 50
const CONTRACT_PAGE_SIZE = 50
const PRICE_PREVIEW_LIMIT = 3

const PROFILE_FIELDS = [
  { key: 'contact', label: '联系人' },
  { key: 'tel', label: '电话' },
  { key: 'email', label: '邮箱' },
  { key: 'addr', label: '地址' },
  { key: 'wechat', label: '微信号' },
  { key: 'legal', label: '法定代表人' },
  { key: 'credit_code', label: '统一社会信用代码' },
  { key: 'bank_name', label: '对公账户名' },
  { key: 'bank_account', label: '对公账号' },
  { key: 'bank_open', label: '开户行' },
]

const route = useRoute()
const router = useRouter()

function tabFromRoute(): TabKey {
  const tab = String(route.query.tab || 'suppliers')
  return tab === 'products' || tab === 'contracts' ? tab : 'suppliers'
}

const activeTab = ref<TabKey>(tabFromRoute())

// 标题 + 标签 + 工具栏整体吸顶；把实际高度写给 CSS，供表头吸顶偏移使用
const pageRef = ref<HTMLElement | null>(null)
const headRef = ref<HTMLElement | null>(null)
let headObserver: ResizeObserver | null = null

function syncHeadHeight(): void {
  const head = headRef.value
  const page = pageRef.value
  if (!head || !page) return
  page.style.setProperty('--ov-head-h', `${head.offsetHeight}px`)
}

// ---------------- 供应商列表 ----------------
const suppliers = ref<Supplier[]>([])
const suppliersLoading = ref(false)
const supplierQuery = ref('')
const supplierFilter = ref<SupplierFilter>('all')
const supplierPage = ref(1)

const supplierNames = computed(() => suppliers.value.map((s) => s.name).sort((a, b) => a.localeCompare(b, 'zh-Hans-CN')))

const filteredSuppliers = computed(() => {
  const q = supplierQuery.value.trim().toLowerCase()
  return suppliers.value.filter((s) => {
    if (supplierFilter.value === 'with' && (s.contract_count || 0) === 0) return false
    if (supplierFilter.value === 'zero' && (s.contract_count || 0) > 0) return false
    return !q || (s.name || '').toLowerCase().includes(q)
  })
})

const pagedSuppliers = computed(() => {
  const start = (supplierPage.value - 1) * SUPPLIER_PAGE_SIZE
  return filteredSuppliers.value.slice(start, start + SUPPLIER_PAGE_SIZE)
})

watch([supplierQuery, supplierFilter], () => {
  supplierPage.value = 1
})

watch(filteredSuppliers, (list) => {
  const maxPage = Math.max(1, Math.ceil(list.length / SUPPLIER_PAGE_SIZE))
  if (supplierPage.value > maxPage) supplierPage.value = maxPage
})

function supplierPhone(s: Supplier): string {
  return s.profile?.tel || s.phone || ''
}

function supplierProfileValue(s: Supplier, key: string): string {
  const profile = s.profile as unknown as Record<string, string> | undefined
  if (key === 'tel') return profile?.tel || s.phone || ''
  return profile?.[key] || ''
}

async function loadSuppliers(): Promise<void> {
  suppliersLoading.value = true
  try {
    const all: Supplier[] = []
    let offset = 0
    let total = 0
    for (let i = 0; i < 20; i += 1) {
      const res = await fetchSuppliers(200, offset)
      const items = res.items || []
      all.push(...items)
      total = res.total || 0
      offset += items.length
      if (!items.length || all.length >= total) break
    }
    suppliers.value = all
  } catch (e) {
    ElMessage.error('读取供应商失败：' + (e as Error).message)
  } finally {
    suppliersLoading.value = false
  }
}

// ---------------- 供应商详情 / 编辑 ----------------
const supplierDrawer = ref(false)
const supplierEditMode = ref(false)
const supplierDetail = ref<Supplier | null>(null)
const supplierSaving = ref(false)
const supplierForm = reactive<Record<string, string>>({
  name: '',
  credit_code: '',
  contact: '',
  tel: '',
  email: '',
  addr: '',
  wechat: '',
  legal: '',
  bank_name: '',
  bank_account: '',
  bank_open: '',
})

function fillSupplierForm(s: Supplier): void {
  const profile = (s.profile || {}) as unknown as Record<string, unknown>
  supplierForm.name = s.name || ''
  for (const field of PROFILE_FIELDS) {
    const value = field.key === 'tel' ? profile.tel || s.phone || '' : profile[field.key] || ''
    supplierForm[field.key] = String(value ?? '')
  }
}

function openSupplier(s: Supplier, edit = false): void {
  supplierDetail.value = s
  fillSupplierForm(s)
  supplierEditMode.value = edit
  supplierDrawer.value = true
}

function onSupplierRowClick(row: Supplier): void {
  openSupplier(row, false)
}

function editSupplierRow(row: Supplier): void {
  openSupplier(row, true)
}

function cancelSupplierEdit(): void {
  if (supplierDetail.value) fillSupplierForm(supplierDetail.value)
  supplierEditMode.value = false
}

const supplierConfirmVisible = ref(false)
const supplierConfirmData = ref<{
  original: Supplier
  target: Supplier | null
  changes: ChangeRow[]
  newName: string
  payload: SupplierUpdateRequest
} | null>(null)

function requestSupplierSave(): void {
  const original = supplierDetail.value
  if (!original) return
  const newName = supplierForm.name.trim()
  if (!newName) {
    ElMessage.warning('供应商名称不能为空')
    return
  }
  const changes: ChangeRow[] = []
  if (newName !== original.name) {
    changes.push({ label: '供应商名称', old: original.name, next: newName })
  }
  const profile: Record<string, string> = {}
  for (const field of PROFILE_FIELDS) {
    const oldValue = supplierProfileValue(original, field.key)
    const newValue = String(supplierForm[field.key] ?? '').trim()
    if (newValue !== oldValue) {
      changes.push({ label: field.label, old: oldValue, next: newValue })
      profile[field.key] = newValue
    }
  }
  if (!changes.length) {
    ElMessage.info('没有修改')
    return
  }
  const target = newName !== original.name
    ? suppliers.value.find((s) => s.name === newName) || null
    : null
  const payload: SupplierUpdateRequest = { name: original.name }
  if (newName !== original.name) payload.new_name = newName
  if (Object.keys(profile).length) payload.profile = profile
  supplierConfirmData.value = { original, target, changes, newName, payload }
  supplierConfirmVisible.value = true
}

async function confirmSupplierSave(): Promise<void> {
  const data = supplierConfirmData.value
  if (!data) return
  supplierSaving.value = true
  try {
    const res = await updateSupplier(data.payload)
    if (!res.ok) {
      ElMessage.error(res.message || '保存失败')
      return
    }
    ElMessage.success(res.data.message || '已保存')
    supplierConfirmVisible.value = false
    supplierDrawer.value = false
    await Promise.all([loadSuppliers(), refreshAllStatus()])
  } finally {
    supplierSaving.value = false
  }
}

// ---------------- 产品库列表 ----------------
const products = ref<Product[]>([])
const productTotal = ref(0)
const productPage = ref(1)
const productQuery = ref('')
const productSupplierFilter = ref('')
const productCategoryFilter = ref('')
const productCategories = ref<string[]>([])
const productLoading = ref(false)
let productTimer: number | null = null

function onProductFilterChange(): void {
  if (productTimer) {
    window.clearTimeout(productTimer)
    productTimer = null
  }
  productPage.value = 1
  void loadProducts()
}

watch(productQuery, () => {
  if (productTimer) window.clearTimeout(productTimer)
  productTimer = window.setTimeout(() => {
    productTimer = null
    productPage.value = 1
    void loadProducts()
  }, 350)
})

async function loadFacets(): Promise<void> {
  try {
    const res = await fetchProductFacets()
    if (res.ok) productCategories.value = res.data.categories || []
  } catch {
    /* 分类下拉读取失败不影响列表 */
  }
}

async function loadProducts(): Promise<void> {
  productLoading.value = true
  try {
    const res = await fetchProductsPage({
      q: productQuery.value.trim() || undefined,
      supplier: productSupplierFilter.value || undefined,
      category: productCategoryFilter.value || undefined,
      limit: PRODUCT_PAGE_SIZE,
      offset: (productPage.value - 1) * PRODUCT_PAGE_SIZE,
    })
    if (!res.ok) {
      ElMessage.error(res.message || '读取产品库失败')
      return
    }
    products.value = res.data.items || []
    productTotal.value = res.data.total || 0
    if (!products.value.length && productPage.value > 1 && productTotal.value > 0) {
      productPage.value = Math.max(1, Math.ceil(productTotal.value / PRODUCT_PAGE_SIZE))
    }
  } catch (e) {
    ElMessage.error('读取产品库失败：' + (e as Error).message)
  } finally {
    productLoading.value = false
  }
}

// ---------------- 产品详情 / 编辑 ----------------
const productDrawer = ref(false)
const productEditMode = ref(false)
const productDetail = ref<Product | null>(null)
const productSaving = ref(false)
const productEditImages = ref<string[]>([])
const productForm = reactive({
  name: '',
  spec: '',
  aliases: [] as string[],
  categories: [] as string[],
  suppliers: [] as string[],
  image: '',
  altImages: [] as string[],
})

const productAliasOptions = computed(() => {
  const merged = new Set<string>()
  for (const alias of productDetail.value?.aliases || []) merged.add(alias)
  for (const alias of productForm.aliases) merged.add(alias)
  return Array.from(merged)
})

function fillProductForm(p: Product): void {
  productForm.name = p.name || ''
  productForm.spec = p.spec || ''
  productForm.aliases = [...(p.aliases || [])]
  productForm.categories = [...(p.categories || [])]
  productForm.suppliers = [...(p.suppliers || [])]
  productForm.image = p.image || ''
  productForm.altImages = [...(p.alt_images || [])]
  productEditImages.value = Array.from(new Set([p.image || '', ...(p.alt_images || [])].filter(Boolean)))
}

function openProduct(p: Product, edit = false): void {
  productDetail.value = p
  fillProductForm(p)
  productEditMode.value = edit
  productDrawer.value = true
}

function onProductRowClick(row: Product): void {
  openProduct(row, false)
}

function editProductRow(row: Product): void {
  openProduct(row, true)
}

function startProductEdit(): void {
  if (!productDetail.value) return
  fillProductForm(productDetail.value)
  productEditMode.value = true
}

function cancelProductEdit(): void {
  if (productDetail.value) fillProductForm(productDetail.value)
  productEditMode.value = false
}

function setProductPrimary(file: string): void {
  const previous = productForm.image
  productForm.image = file
  productForm.altImages = productForm.altImages.filter((item) => item !== file)
  if (previous && previous !== file && productEditImages.value.includes(previous)
    && !productForm.altImages.includes(previous)) {
    productForm.altImages.push(previous)
  }
}

function removeProductAlt(file: string): void {
  productForm.altImages = productForm.altImages.filter((item) => item !== file)
}

function addProductAlt(file: string): void {
  if (file !== productForm.image && !productForm.altImages.includes(file)) {
    productForm.altImages.push(file)
  }
}

function normalizeList(values: string[]): string[] {
  const result: string[] = []
  for (const value of values) {
    const text = String(value || '').trim()
    if (text && !result.includes(text)) result.push(text)
  }
  return result
}

const productConfirmVisible = ref(false)
const productConfirmData = ref<{
  original: Product
  target: Product | null
  changes: ChangeRow[]
  newName: string
  newSpec: string
  renamed: boolean
  payload: ProductUpdateRequest
} | null>(null)

async function requestProductSave(): Promise<void> {
  const original = productDetail.value
  if (!original) return
  const name = productForm.name.trim()
  const spec = productForm.spec.trim()
  if (!name) {
    ElMessage.warning('产品名称不能为空')
    return
  }
  const aliases = normalizeList(productForm.aliases)
  const categories = normalizeList(productForm.categories)
  const suppliers = normalizeList(productForm.suppliers)
  const image = productForm.image
  const altImages = normalizeList(productForm.altImages).filter((item) => item !== image)
  const origAliases = normalizeList(original.aliases || [])
  const origCategories = normalizeList(original.categories || [])
  const origSuppliers = normalizeList(original.suppliers || [])
  const origImage = original.image || ''
  const origAlts = normalizeList(original.alt_images || [])
  const changes: ChangeRow[] = []
  if (name !== (original.name || '')) changes.push({ label: '产品名称', old: original.name || '', next: name })
  if (spec !== (original.spec || '')) changes.push({ label: '规格', old: original.spec || '', next: spec })
  if (JSON.stringify(aliases) !== JSON.stringify(origAliases)) {
    changes.push({ label: '别名', old: origAliases.join('、'), next: aliases.join('、') })
  }
  if (JSON.stringify(categories) !== JSON.stringify(origCategories)) {
    changes.push({ label: '分类', old: origCategories.join('、'), next: categories.join('、') })
  }
  if (JSON.stringify(suppliers) !== JSON.stringify(origSuppliers)) {
    changes.push({ label: '供应商归属', old: origSuppliers.join('、'), next: suppliers.join('、') })
  }
  if (image !== origImage) changes.push({ label: '主图', old: origImage, next: image })
  if (JSON.stringify(altImages) !== JSON.stringify(origAlts)) {
    changes.push({ label: '备选图', old: origAlts.join('、'), next: altImages.join('、') })
  }
  if (!changes.length) {
    ElMessage.info('没有修改')
    return
  }
  const renamed = name !== (original.name || '') || spec !== (original.spec || '')
  let target: Product | null = null
  if (renamed) {
    try {
      const res = await matchProduct(name, spec)
      if (!res.ok) {
        ElMessage.error(res.message || '检查同名产品失败')
        return
      }
      if (res.data && res.data.id !== original.id) target = res.data
    } catch (e) {
      ElMessage.error('检查同名产品失败：' + (e as Error).message)
      return
    }
  }
  const payload: ProductUpdateRequest = {
    name,
    spec,
    aliases,
    categories,
    suppliers,
    image,
    alt_images: altImages,
  }
  productConfirmData.value = {
    original, target, changes, newName: name, newSpec: spec, renamed, payload,
  }
  productConfirmVisible.value = true
}

async function confirmProductSave(): Promise<void> {
  const data = productConfirmData.value
  if (!data) return
  productSaving.value = true
  try {
    const res = await updateProduct(data.original.id || '', data.payload)
    if (!res.ok) {
      ElMessage.error(res.message || '保存失败')
      return
    }
    ElMessage.success(res.data.message || '已保存')
    productConfirmVisible.value = false
    productDrawer.value = false
    await Promise.all([loadProducts(), loadFacets(), loadSuppliers(), refreshAllStatus()])
  } finally {
    productSaving.value = false
  }
}

// ---------------- 合同台账 ----------------
const contracts = ref<ContractRecord[]>([])
const contractTotal = ref(0)
const contractPage = ref(1)
const contractQuery = ref('')
const contractSupplierFilter = ref('')
const contractLoading = ref(false)
let contractTimer: number | null = null

function onContractFilterChange(): void {
  if (contractTimer) {
    window.clearTimeout(contractTimer)
    contractTimer = null
  }
  contractPage.value = 1
  void loadContracts()
}

watch(contractQuery, () => {
  if (contractTimer) window.clearTimeout(contractTimer)
  contractTimer = window.setTimeout(() => {
    contractTimer = null
    contractPage.value = 1
    void loadContracts()
  }, 350)
})

async function loadContracts(): Promise<void> {
  contractLoading.value = true
  try {
    const res = await fetchContracts({
      q: contractQuery.value.trim() || undefined,
      supplier: contractSupplierFilter.value || undefined,
      supplier_exact: !!contractSupplierFilter.value,
      limit: CONTRACT_PAGE_SIZE,
      offset: (contractPage.value - 1) * CONTRACT_PAGE_SIZE,
    })
    if (!res.ok) {
      ElMessage.error(res.message || '读取合同台账失败')
      return
    }
    contracts.value = res.data.items || []
    contractTotal.value = res.data.total || 0
    if (!contracts.value.length && contractPage.value > 1 && contractTotal.value > 0) {
      contractPage.value = Math.max(1, Math.ceil(contractTotal.value / CONTRACT_PAGE_SIZE))
    }
  } catch (e) {
    ElMessage.error('读取合同台账失败：' + (e as Error).message)
  } finally {
    contractLoading.value = false
  }
}

// 进入页面就先取产品库 / 合同台账的总数，没点过的标签也显示正确数量
async function loadTabCounts(): Promise<void> {
  try {
    const [prod, cont] = await Promise.all([
      fetchProductsPage({ limit: 1, offset: 0 }),
      fetchContracts({ limit: 1, offset: 0 }),
    ])
    if (prod.ok) productTotal.value = prod.data.total || 0
    if (cont.ok) contractTotal.value = cont.data.total || 0
  } catch {
    /* 标签计数失败不影响当前标签使用 */
  }
}

// ---------------- 标签切换 ----------------
const tabItems = computed(() => [
  { key: 'suppliers' as TabKey, label: `供应商（${suppliers.value.length}）` },
  { key: 'products' as TabKey, label: `产品库（${productTotal.value}）` },
  { key: 'contracts' as TabKey, label: `合同台账（${contractTotal.value}）` },
])

function switchTab(tab: TabKey): void {
  activeTab.value = tab
  if (String(route.query.tab || 'suppliers') !== tab) {
    void router.replace({ path: '/overview', query: { tab } })
  }
}

function loadTab(tab: TabKey): Promise<void> | void {
  if (tab === 'suppliers') return loadSuppliers()
  if (tab === 'products') {
    void loadFacets()
    return loadProducts()
  }
  return loadContracts()
}

function selectTab(tab: TabKey): void {
  if (activeTab.value === tab) return
  switchTab(tab)
  void loadTab(tab)
  void nextTick(syncHeadHeight)
}

watch(() => route.query.tab, () => {
  const tab = tabFromRoute()
  if (activeTab.value !== tab) {
    activeTab.value = tab
    void loadTab(tab)
  }
})

function goTabWithSupplier(tab: 'products' | 'contracts', name: string): void {
  supplierDrawer.value = false
  if (tab === 'products') {
    productSupplierFilter.value = name
    productQuery.value = ''
    productCategoryFilter.value = ''
    productPage.value = 1
  } else {
    contractSupplierFilter.value = name
    contractQuery.value = ''
    contractPage.value = 1
  }
  switchTab(tab)
  void loadTab(tab)
}

// ---------------- 展示辅助 ----------------
function imageSrc(file: string): string {
  return `/图片/${encodeURIComponent(file)}`
}

function formatPrice(value: number): string {
  const num = Number(value)
  if (!Number.isFinite(num)) return String(value)
  return '¥' + String(Math.round(num * 100) / 100)
}

function priceHistoryText(p: Product): string {
  const all = p.price_history || []
  if (!all.length) return '—'
  const shown = all.slice(0, PRICE_PREVIEW_LIMIT).map(formatPrice).join(' / ')
  return all.length > PRICE_PREVIEW_LIMIT ? shown + ' …' : shown
}

function termText(row: ContractRecord): string {
  const start = row.start_date || ''
  const end = row.end_date || ''
  if (start && end) return `${start} ~ ${end}`
  return start || end || '—'
}

function pagerLayout(total: number, pageSize: number): string {
  return total > pageSize ? 'prev, pager, next, jumper' : 'prev, pager, next'
}

onMounted(async () => {
  const tab = tabFromRoute()
  activeTab.value = tab
  if (typeof ResizeObserver !== 'undefined' && headRef.value) {
    headObserver = new ResizeObserver(syncHeadHeight)
    headObserver.observe(headRef.value)
  }
  await nextTick()
  syncHeadHeight()
  window.addEventListener('resize', syncHeadHeight)
  await Promise.all([
    loadSuppliers(),
    loadTabCounts(),
    tab === 'products' ? Promise.all([loadProducts(), loadFacets()]) : Promise.resolve(),
    tab === 'contracts' ? loadContracts() : Promise.resolve(),
  ])
  await nextTick()
  syncHeadHeight()
})

onBeforeUnmount(() => {
  if (productTimer) window.clearTimeout(productTimer)
  if (contractTimer) window.clearTimeout(contractTimer)
  if (headObserver) {
    headObserver.disconnect()
    headObserver = null
  }
  window.removeEventListener('resize', syncHeadHeight)
})
</script>

<style scoped>
.overview-page {
  display: block;
}

.ov-sticky-head {
  position: sticky;
  top: 0;
  z-index: 30;
  margin-top: -12px;
  padding: 12px 0 0;
  background: var(--surface-sunken);
}

.ov-sticky-head .page-head {
  margin-bottom: 10px;
}

.ov-sticky-head .toolbar {
  margin: 12px 0 0;
  padding-bottom: 10px;
}

.ov-tabbar {
  display: flex;
  align-items: center;
  gap: 32px;
  border-bottom: 1px solid var(--border);
}

.ov-tab {
  position: relative;
  height: 40px;
  padding: 0;
  border: 0;
  background: transparent;
  font: inherit;
  font-size: 14px;
  color: var(--el-text-color-primary, #303133);
  cursor: pointer;
  white-space: nowrap;
}

.ov-tab:hover {
  color: var(--el-color-primary);
}

.ov-tab.active {
  color: var(--el-color-primary);
  font-weight: 500;
}

.ov-tab.active::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: -1px;
  height: 2px;
  background: var(--el-color-primary);
}

.ov-pane {
  padding-top: 0;
}

.toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.search-input {
  width: 260px;
}

.filter-select {
  width: 220px;
}

.hint {
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.7;
}

.ov-table {
  width: 100%;
  border-radius: 10px;
  overflow: visible;
}

.ov-table :deep(.el-table__header-wrapper) {
  position: sticky;
  top: var(--ov-head-h, 0px);
  z-index: 20;
  background: var(--el-table-header-bg-color, #fff);
  box-shadow: 0 6px 8px -8px rgba(15, 23, 42, 0.16);
}

.clickable-rows :deep(.el-table__row) {
  cursor: pointer;
}

.name-text {
  font-weight: 500;
  color: var(--text-strong);
}

.ellipsis {
  display: inline-block;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  vertical-align: bottom;
}

.thumb {
  width: 40px;
  height: 40px;
  object-fit: cover;
  border-radius: 7px;
  border: 1px solid var(--border-soft);
  background: #fff;
}

.tag {
  display: inline-block;
  margin-left: 6px;
  padding: 0 7px;
  border-radius: 999px;
  font-size: 11px;
  line-height: 18px;
  background: var(--info-tint);
  border: 1px solid var(--info-border);
  color: var(--info-strong);
  white-space: nowrap;
}

.tag-zero {
  background: var(--muted-tint);
  border-color: var(--border);
  color: var(--text-muted);
}

.tag-hidden {
  background: var(--warning-tint);
  border-color: var(--warning-border);
  color: var(--warning-strong);
}

.tag-primary {
  background: var(--success-tint);
  border-color: var(--success-border);
  color: var(--success-strong);
}

.pager {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 12px;
  padding: 12px 0 2px;
}

.pager-total {
  font-size: 13px;
  color: var(--text-muted);
  white-space: nowrap;
}

.contract-detail {
  padding: 6px 14px 6px 44px;
  font-size: 13px;
  line-height: 1.9;
  color: var(--text);
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.contract-detail .lbl,
.drawer-name + .desc + .drawer-sec + .desc :deep(.el-descriptions__label) {
  color: var(--text-muted);
}

.drawer-name {
  font-size: 16px;
  font-weight: 650;
  color: var(--text-strong);
  margin-bottom: 10px;
  line-height: 1.5;
  word-break: break-all;
}

.drawer-sec {
  margin: 14px 0 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-strong);
}

.desc {
  margin-bottom: 10px;
}

.drawer-form {
  padding-right: 6px;
}

.full {
  width: 100%;
}

.drawer-foot {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid var(--border-soft);
}

.product-head {
  display: flex;
  gap: 14px;
  align-items: flex-start;
  margin-bottom: 12px;
}

.detail-img {
  width: 84px;
  height: 84px;
  object-fit: cover;
  border-radius: 10px;
  border: 1px solid var(--border-soft);
  background: #fff;
  flex: none;
}

.img-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(132px, 1fr));
  gap: 10px;
  width: 100%;
}

.img-card {
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 6px;
  background: #fbfcfe;
}

.img-card.primary {
  border-color: var(--success-border);
  background: var(--success-tint);
}

.img-card img {
  width: 100%;
  height: 84px;
  object-fit: cover;
  border-radius: 6px;
  background: #fff;
  display: block;
}

.img-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 2px 6px;
  margin-top: 5px;
}

.img-actions .tag {
  margin-left: 0;
}

.confirm-body {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.confirm-title {
  font-weight: 600;
  color: var(--text-strong);
}

.changes-table {
  width: 100%;
}

.changes-table .old-val {
  color: var(--text-muted);
  word-break: break-all;
}

.changes-table .new-val {
  color: var(--text-strong);
  font-weight: 500;
  word-break: break-all;
}

.warn-box,
.info-box {
  border-radius: 10px;
  padding: 10px 12px;
  font-size: 13px;
  line-height: 1.75;
}

.warn-box {
  background: #fff9ee;
  border: 1px solid #f4e2c2;
  color: #6b4a12;
}

.warn-title {
  font-weight: 600;
  margin-bottom: 3px;
}

.warn-box ul {
  margin: 6px 0 0;
  padding-left: 18px;
}

.info-box {
  background: var(--info-tint);
  border: 1px solid var(--info-border);
  color: var(--text);
}

.warn-text {
  color: var(--warning-strong);
}

.confirm-tip {
  font-size: 12px;
  color: var(--text-muted);
}

@media (max-width: 980px) {
  .search-input,
  .filter-select {
    width: 100%;
  }
}
</style>
