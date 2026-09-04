import './index.css'
import { createApp } from 'vue'
import { FrappeUI, frappeRequest, setConfig } from 'frappe-ui'
import App from './App.vue'

setConfig('resourceFetcher', frappeRequest)

const app = createApp(App)
app.use(FrappeUI)

const roots = document.querySelectorAll('[data-jcnp-student-app]:not([data-v-app])')
const root = roots[roots.length - 1]

if (root) {
  app.mount(root)
}
