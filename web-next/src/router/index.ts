import { createRouter, createWebHashHistory } from 'vue-router'

import ContractPage from '../pages/ContractPage.vue'
import OrderPage from '../pages/OrderPage.vue'

export default createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/', name: 'order', component: OrderPage },
    { path: '/contract', name: 'contract', component: ContractPage },
  ],
})
