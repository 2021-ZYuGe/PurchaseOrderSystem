import { createRouter, createWebHashHistory } from 'vue-router'

import ContractPage from '../pages/ContractPage.vue'
import DataPage from '../pages/DataPage.vue'
import DownloadPage from '../pages/DownloadPage.vue'
import ExpiryPage from '../pages/ExpiryPage.vue'
import OrderPage from '../pages/OrderPage.vue'
import OverviewPage from '../pages/OverviewPage.vue'

export default createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/', name: 'order', component: OrderPage },
    { path: '/contract', name: 'contract', component: ContractPage },
    { path: '/expiry', name: 'expiry', component: ExpiryPage },
    { path: '/download', name: 'download', component: DownloadPage },
    { path: '/overview', name: 'overview', component: OverviewPage },
    { path: '/data', name: 'data', component: DataPage },
  ],
})
