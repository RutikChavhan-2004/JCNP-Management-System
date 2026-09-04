<template>
  <div>
    <div class="mb-6 flex flex-wrap items-start justify-between gap-4">
      <div>
        <div class="desk-label">Assessments / {{ shortName }}</div>
        <h1 class="desk-page-title mt-1">{{ title }}</h1>
        <p class="mt-1 max-w-2xl text-ink-gray-6">{{ subtitle }}</p>
      </div>
      <div class="flex gap-2">
        <Badge :label="assessment?.status || 'Loading'" :theme="assessment?.status === 'Completed' ? 'green' : 'blue'" size="lg" />
        <Button label="Export" :icon-left="Download" @click="window.print()" />
      </div>
    </div>

    <div v-if="loading" class="grid min-h-[55vh] place-items-center"><LoadingIndicator class="w-8" /></div>
    <div v-else-if="error" class="desk-card p-8 text-center">
      <AlertCircle class="mx-auto size-8 text-ink-red-3" />
      <h2 class="mt-3 font-semibold">Assessment load nahi hua</h2>
      <p class="mt-1 text-ink-gray-6">{{ error }}</p>
      <Button class="mt-4" variant="solid" label="Try again" @click="load" />
    </div>

    <template v-else-if="assessment?.status === 'Completed'">
      <div class="mb-4 rounded-lg border border-outline-green-2 bg-surface-green-1 p-4 text-ink-green-3">
        Completed {{ formatDate(assessment.completed_on) }} · {{ questions.length }} of {{ questions.length }} questions answered · scored on a 1–4 scale.
      </div>
      <div v-if="type === 'riasec'" class="desk-card mb-5 p-5">
        <div class="flex flex-wrap items-center gap-5">
          <div class="grid min-h-24 min-w-32 place-items-center rounded-lg bg-surface-violet-1 px-5 text-center">
            <div><div class="text-3xl font-semibold tracking-widest text-ink-violet-1">{{ assessment.holland_code || '—' }}</div><div class="desk-label mt-1">Holland code</div></div>
          </div>
          <div><h2 class="font-semibold">{{ leadingDomains.join(' · ') || 'Career interests' }}</h2><p class="mt-1 max-w-2xl text-ink-gray-6">Your strongest interest areas form a starting point for career exploration, not a final decision.</p></div>
        </div>
      </div>
      <section class="desk-card overflow-hidden">
        <div class="desk-card-head"><h2 class="font-semibold">Your scores</h2><span class="text-p-sm text-ink-gray-5">Highest first</span></div>
        <div class="divide-y divide-outline-gray-1 px-4">
          <div v-for="(item, index) in domainScores" :key="item.name" class="py-4">
            <div class="flex items-center gap-2"><span class="font-medium">{{ item.name }}</span><Badge :label="index === 0 ? 'Top' : band(item.average)" :theme="index === 0 ? 'green' : 'violet'" /><span class="ml-auto text-p-sm-medium text-ink-gray-7">{{ item.average.toFixed(2) }} / 4</span></div>
            <Progress class="mt-2" :value="item.average * 25" size="md" />
            <p class="mt-2 text-p-sm text-ink-gray-5">{{ description(item.name) }}</p>
          </div>
        </div>
      </section>
      <section class="desk-card mt-5 overflow-hidden">
        <div class="desk-card-head"><h2 class="font-semibold">Your responses</h2><Badge :label="`${questions.length} answers`" /></div>
        <div class="max-h-80 overflow-auto"><div v-for="question in questions" :key="question.name" class="desk-table-row grid-cols-[44px_minmax(0,1fr)_70px] gap-3"><span class="text-ink-gray-5">{{ question.question_no }}</span><span>{{ question.question }}</span><span class="text-right font-medium">{{ question.score }} / 4</span></div></div>
      </section>
    </template>

    <template v-else-if="currentQuestion">
      <section class="desk-card mb-5 p-4">
        <div class="mb-3 flex items-center justify-between text-p-sm"><span class="text-ink-gray-5">Assessment progress</span><strong>Question {{ currentIndex + 1 }} of {{ questions.length }}</strong></div>
        <Progress :value="questionProgress" size="lg" />
      </section>
      <section class="desk-card p-6 md:p-8">
        <Badge :label="currentQuestion.domain || shortName" theme="violet" />
        <h2 class="mt-4 max-w-3xl text-xl font-semibold leading-8">{{ currentQuestion.question }}</h2>
        <div class="mt-7 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <button v-for="option in options" :key="option.score" class="min-h-28 rounded-lg border p-4 text-center transition hover:bg-surface-gray-1" :class="answers[currentQuestion.name] === option.score ? 'border-outline-gray-8 bg-surface-gray-2 shadow-sm' : 'border-outline-gray-2 bg-surface-base'" @click="selectAnswer(option.score)">
            <span class="mx-auto grid size-8 place-items-center rounded-full" :class="answers[currentQuestion.name] === option.score ? 'bg-surface-gray-7 text-white' : 'bg-surface-gray-2 text-ink-gray-7'">{{ option.score }}</span>
            <span class="mt-3 block text-p-base-medium">{{ option.label }}</span>
          </button>
        </div>
      </section>
      <div class="mt-5 flex justify-between">
        <Button label="Previous" :icon-left="ArrowLeft" :disabled="currentIndex === 0" @click="currentIndex--" />
        <Button v-if="currentIndex < questions.length - 1" variant="solid" label="Next" :icon-right="ArrowRight" :disabled="!answers[currentQuestion.name]" @click="next" />
        <Button v-else variant="solid" theme="green" label="Submit assessment" :icon-right="Check" :disabled="answeredCount !== questions.length" @click="confirmSubmit = true" />
      </div>
    </template>
  </div>

  <Dialog v-model:open="confirmSubmit" title="Submit assessment?" size="sm">
    <template #default><p class="text-ink-gray-6">All {{ questions.length }} responses will be submitted. Answers cannot be changed after completion.</p></template>
    <template #actions="{ close }"><div class="flex justify-end gap-2"><Button label="Review answers" @click="close" /><Button variant="solid" theme="green" label="Submit" :loading="submitting" @click="submit" /></div></template>
  </Dialog>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { Badge, Button, Dialog, LoadingIndicator, Progress, toast } from 'frappe-ui'
import { AlertCircle, ArrowLeft, ArrowRight, Check, Download } from 'lucide-vue-next'
import { call } from '@/utils/api'

const props = defineProps({ type: { type: String, required: true } })
const assessment = ref(null)
const loading = ref(false)
const submitting = ref(false)
const error = ref('')
const currentIndex = ref(0)
const answers = ref({})
const confirmSubmit = ref(false)
const window = globalThis.window
const options = [{ score: 1, label: 'Strongly Disagree' }, { score: 2, label: 'Disagree' }, { score: 3, label: 'Agree' }, { score: 4, label: 'Strongly Agree' }]
const config = computed(() => props.type === 'mi' ? { short: 'MI', title: 'Multiple Intelligences', subtitle: 'Eight ways of learning and thinking, scored from your own answers.', start: 'start_mi_assessment', get: 'get_mi_assessment', save: 'save_mi_answer', submit: 'submit_mi_assessment' } : { short: 'RIASEC', title: 'RIASEC Career Interests', subtitle: 'Explore the work and environments you are naturally drawn toward.', start: 'start_riasec_assessment', get: 'get_riasec_assessment', save: 'save_riasec_answer', submit: 'submit_riasec_assessment' })
const shortName = computed(() => config.value.short)
const title = computed(() => config.value.title)
const subtitle = computed(() => config.value.subtitle)
const questions = computed(() => assessment.value?.questions || [])
const currentQuestion = computed(() => questions.value[currentIndex.value])
const answeredCount = computed(() => Object.values(answers.value).filter(Boolean).length)
const questionProgress = computed(() => questions.value.length ? Math.round((currentIndex.value + 1) / questions.value.length * 100) : 0)
const leadingDomains = computed(() => domainScores.value.slice(0, 3).map(item => item.name))
const domainScores = computed(() => {
  const grouped = {}
  questions.value.forEach(item => { if (!grouped[item.domain]) grouped[item.domain] = []; if (item.score) grouped[item.domain].push(Number(item.score)) })
  return Object.entries(grouped).map(([name, values]) => ({ name, average: values.reduce((sum, value) => sum + value, 0) / values.length })).sort((a, b) => b.average - a.average)
})

const miDescriptions = { Linguistic: 'Learning through words, reading, writing and explaining ideas.', 'Logical-Mathematical': 'Learning through patterns, reasoning and problem solving.', Spatial: 'Learning through images, diagrams and design.', 'Bodily-Kinesthetic': 'Learning through movement and hands-on practice.', Musical: 'Learning through rhythm, sound and musical patterns.', Interpersonal: 'Learning through discussion, teamwork and understanding people.', Intrapersonal: 'Learning through reflection and independent goals.', Naturalistic: 'Learning through observation and the natural world.' }
const riasecDescriptions = { Realistic: 'Practical, hands-on work with tools or the physical world.', Investigative: 'Analytical work involving research and discovery.', Artistic: 'Creative work involving expression and original ideas.', Social: 'People-centred work involving teaching and helping.', Enterprising: 'Work involving leadership, persuasion and initiative.', Conventional: 'Structured work involving detail, systems and organisation.' }
function description(name) { return (props.type === 'mi' ? miDescriptions : riasecDescriptions)[name] || 'A part of your assessment profile.' }
function band(value) { return value >= 3.25 ? 'Strong' : value >= 2.5 ? 'Developing' : 'Emerging' }
function formatDate(value) { if (!value) return ''; const date = new Date(String(value).replace(' ', 'T')); return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' }) }

async function load() {
  loading.value = true; error.value = ''
  try {
    await call(`jcnp_management.api.${config.value.start}`)
    assessment.value = await call(`jcnp_management.api.${config.value.get}`)
    const restored = {}; questions.value.forEach(item => { if (item.score) restored[item.name] = Number(item.score) }); answers.value = restored
    const firstUnanswered = questions.value.findIndex(item => !restored[item.name]); currentIndex.value = firstUnanswered >= 0 ? firstUnanswered : 0
  } catch (e) { error.value = e?.messages?.join(' ') || e?.message || 'Please refresh and try again.' }
  finally { loading.value = false }
}
async function selectAnswer(score) {
  const question = currentQuestion.value; answers.value = { ...answers.value, [question.name]: score }
  try { await call(`jcnp_management.api.${config.value.save}`, { item_name: question.name, score }) }
  catch (e) { toast.error('Answer save nahi hua. Please try again.') }
}
function next() { if (answers.value[currentQuestion.value.name]) currentIndex.value++ }
async function submit() {
  submitting.value = true
  try {
    const payload = questions.value.map(item => ({ question: item.name, score: answers.value[item.name] }))
    await call(`jcnp_management.api.${config.value.submit}`, { assessment: assessment.value.assessment, answers: JSON.stringify(payload) })
    toast.success(`${shortName.value} Assessment submitted successfully.`); confirmSubmit.value = false; await load()
  } catch (e) { toast.error(e?.messages?.join(' ') || e?.message || 'Assessment submit nahi hua.') }
  finally { submitting.value = false }
}

onMounted(load)
</script>
