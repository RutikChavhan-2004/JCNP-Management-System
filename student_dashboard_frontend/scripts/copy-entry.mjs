import { copyFile } from 'node:fs/promises'
import { resolve } from 'node:path'

const source = resolve('../jcnp_management/www/student_dashboard/index.html')
const targets = [
  resolve('../jcnp_management/www/mi-assessment/index.html'),
  resolve('../jcnp_management/www/riasec-assessment/index.html'),
]

await Promise.all(targets.map((target) => copyFile(source, target)))
console.log('Copied Frappe UI entry to MI and RIASEC routes')
