import { createRouter, createWebHashHistory } from 'vue-router'
import Editor from '../views/Editor.vue'
import Graph3D from '../views/Graph3D.vue'

const routes = [
  {
    path: '/',
    name: 'Editor',
    component: Editor
  },
  {
    path: '/graph',
    name: 'Graph3D',
    component: Graph3D
  }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

export default router
