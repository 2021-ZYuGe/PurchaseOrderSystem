import { createRouter, createWebHashHistory } from 'vue-router'

import ContractPage from '../pages/ContractPage.vue'
import DataPage from '../pages/DataPage.vue'
import DownloadPage from '../pages/DownloadPage.vue'
import ExpiryPage from '../pages/ExpiryPage.vue'
import OrderPage from '../pages/OrderPage.vue'

export default createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/', name: 'order', component: OrderPage },
    { path: '/contract', name: 'contract', component: ContractPage },
    { path: '/expiry', name: 'expiry', component: ExpiryPage },
    { path: '/download', name: 'download', component: DownloadPage },
    { path: '/data', name: 'data', component: DataPage },
  ],
})
