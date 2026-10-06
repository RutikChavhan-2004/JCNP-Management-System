<template>
  <ToastProvider />
  <div class="flex bg-surface-base text-p-base" :class="isDeskPage ? 'min-h-[70vh]' : 'min-h-screen'">
    <aside v-if="!isDeskPage" class="fixed inset-y-0 left-0 z-30 hidden w-60 flex-col border-r border-outline-gray-2 bg-surface-gray-1 md:flex">
      <button class="flex h-14 items-center gap-3 px-4 text-left hover:bg-surface-gray-2" @click="go('home')">
        <div class="grid size-8 place-items-center rounded-lg bg-surface-gray-7 text-sm font-semibold text-white">JC</div>
        <div class="min-w-0">
          <div class="truncate text-p-base-medium text-ink-gray-9">JCNP</div>
          <div class="truncate text-p-xs text-ink-gray-5">Student Portal</div>
        </div>
        <ChevronDown class="ml-auto size-4 text-ink-gray-5" />
      </button>

      <div class="px-3 pt-4">
        <Button class="w-full justify-start" variant="subtle" :icon-left="Search" label="Search" @click="searchDialog = true" />
        <button class="desk-nav mt-1" @click="notificationDialog = true">
          <Bell class="size-4 text-ink-gray-6" />
          <span>Notifications</span>
          <Badge v-if="unreadNotifications.length" class="ml-auto" :label="unreadNotifications.length" theme="red" variant="solid" />
        </button>
      </div>

      <nav class="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        <button v-for="item in primaryNav" :key="item.key" class="desk-nav" :class="{ 'desk-nav-active': view === item.key }" @click="go(item.key)">
          <component :is="item.icon" class="size-4 shrink-0 text-ink-gray-6" />
          <span>{{ item.label }}</span>
          <Badge v-if="item.badge" class="ml-auto" :label="item.badge" theme="green" variant="subtle" />
        </button>
      </nav>

      <div class="space-y-1 border-t border-outline-gray-2 p-3">
        <button v-for="item in secondaryNav" :key="item.key" class="desk-nav" :class="{ 'desk-nav-active': view === item.key }" @click="go(item.key)">
          <component :is="item.icon" class="size-4 text-ink-gray-6" />
          <span>{{ item.label }}</span>
        </button>
        <button class="desk-nav text-ink-red-3" @click="logout">
          <LogOut class="size-4" /> Logout
        </button>
        <button class="mt-2 flex w-full items-center gap-3 rounded-md p-2 text-left hover:bg-surface-gray-2" @click="go('account')">
          <Avatar :label="studentName" size="md" theme="violet" />
          <div class="min-w-0">
            <div class="truncate text-p-base-medium">{{ studentName }}</div>
            <div class="truncate text-p-xs text-ink-gray-5">{{ studentSubtitle }}</div>
          </div>
        </button>
      </div>
    </aside>

    <div class="min-w-0 flex-1" :class="{ 'md:ml-60': !isDeskPage }">
      <header v-if="!isDeskPage" class="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-outline-gray-2 bg-surface-base px-4 md:px-6">
        <Button class="md:hidden" variant="ghost" :icon="Menu" @click="mobileMenu = !mobileMenu" />
        <div class="flex min-w-0 items-center gap-2 text-p-base">
          <Monitor class="size-4 text-ink-gray-5" />
          <span class="text-ink-gray-4">/</span>
          <span class="text-ink-gray-6">Student Portal</span>
          <span class="text-ink-gray-4">/</span>
          <span class="truncate font-medium text-ink-gray-9">{{ currentTitle }}</span>
        </div>
        <div class="ml-auto flex items-center gap-2">
          <Button variant="subtle" :icon="Bell" @click="notificationDialog = true" />
          <Button variant="subtle" :icon="RefreshCw" :loading="loading" @click="loadDashboard" />
        </div>
      </header>

      <div v-if="mobileMenu && !isDeskPage" class="fixed inset-0 z-40 bg-black/20 md:hidden" @click.self="mobileMenu = false">
        <div class="h-full w-72 bg-surface-base p-3 shadow-xl">
          <div class="mb-4 flex items-center justify-between px-2 py-1">
            <strong>JCNP Student Portal</strong>
            <Button variant="ghost" :icon="X" @click="mobileMenu = false" />
          </div>
          <button v-for="item in [...primaryNav, ...secondaryNav]" :key="item.key" class="desk-nav" @click="go(item.key)">
            <component :is="item.icon" class="size-4" /> {{ item.label }}
          </button>
        </div>
      </div>

      <main class="mx-auto max-w-[1180px] p-4 md:p-6 lg:p-8">
        <div v-if="loading && !data" class="grid min-h-[60vh] place-items-center"><LoadingIndicator class="w-8" /></div>
        <div v-else-if="error" class="desk-card mx-auto mt-12 max-w-xl p-8 text-center">
          <AlertCircle class="mx-auto mb-3 size-8 text-ink-red-3" />
          <h2 class="text-lg font-semibold">Dashboard load nahi hua</h2>
          <p class="mt-1 text-ink-gray-6">{{ error }}</p>
          <Button class="mt-4" variant="solid" label="Try again" @click="loadDashboard" />
        </div>

        <template v-else-if="data">
          <AssessmentView v-if="assessmentType" :type="assessmentType" />
          <section v-else-if="view === 'home'">
            <div class="desk-page-head">
              <div><div class="desk-label">Student dashboard</div><h1 class="desk-page-title mt-1">Welcome back, {{ firstName }}</h1><p class="mt-1 text-ink-gray-6">{{ welcomeMessage }}</p></div>
              <Button variant="solid" label="Open career profile" :icon-right="ArrowRight" @click="go('career-profile')" />
            </div>

            <div class="desk-stat-grid">
              <article class="desk-card desk-stat-card"><div class="flex items-center justify-between"><div class="text-p-sm text-ink-gray-5">Holland code</div><BriefcaseBusiness class="size-4 text-ink-gray-4" /></div><div class="mt-2 text-2xl font-semibold">{{ holland.code || '—' }}</div><div class="mt-1 truncate text-p-sm text-ink-gray-6">{{ holland.label || 'Assessment pending' }}</div></article>
              <article class="desk-card desk-stat-card"><div class="flex items-center justify-between"><div class="text-p-sm text-ink-gray-5">Overall progress</div><Check class="size-4 text-ink-gray-4" /></div><div class="mt-2 text-2xl font-semibold">{{ progress.percentage || 0 }}%</div><Progress class="mt-3" :value="progress.percentage || 0" size="md" /></article>
              <article class="desk-card desk-stat-card"><div class="flex items-center justify-between"><div class="text-p-sm text-ink-gray-5">Top intelligence</div><GraduationCap class="size-4 text-ink-gray-4" /></div><div class="mt-2 truncate text-lg font-semibold">{{ topIntelligences[0]?.name || '—' }}</div><Badge class="mt-2" :label="score(topIntelligences[0])" theme="violet" /></article>
              <article class="desk-card desk-stat-card"><div class="flex items-center justify-between"><div class="text-p-sm text-ink-gray-5">Navigator</div><UsersRound class="size-4 text-ink-gray-4" /></div><div class="mt-2 truncate text-lg font-semibold">{{ navigatorName || 'Not assigned' }}</div><Badge class="mt-2" :label="data.navigator ? 'Verified' : 'Pending'" :theme="data.navigator ? 'green' : 'amber'" /></article>
            </div>

            <div class="mt-6 grid gap-6">
              <section class="desk-card overflow-hidden">
                <div class="desk-card-head"><div><h2 class="font-semibold">Your progress</h2><p class="text-p-sm text-ink-gray-5">{{ progress.completed_steps || 0 }} of {{ progress.total_steps || 6 }} completed</p></div><Badge :label="`${progress.percentage || 0}%`" theme="blue" /></div>
                <div v-for="(step, index) in progress.steps || []" :key="step.key" class="desk-table-row grid-cols-[28px_minmax(0,1fr)_auto] gap-3 py-2">
                  <div class="grid size-5 place-items-center rounded-full border" :class="step.complete ? 'border-outline-green-2 bg-surface-green-1 text-ink-green-3' : 'border-outline-gray-2 text-ink-gray-5'">
                    <Check v-if="step.complete" class="size-3" /><span v-else class="text-xs">{{ index + 1 }}</span>
                  </div>
                  <div><div class="text-p-base-medium">{{ step.label }}</div><div class="text-p-sm text-ink-gray-5">{{ stepDescription(step) }}</div></div>
                  <Button v-if="stepAction(step)" variant="ghost" :label="stepAction(step).label" @click="stepAction(step).run" />
                </div>
              </section>

              <div>
                <div class="desk-label mb-3">Quick reference</div>
                <div class="grid items-start gap-4 md:grid-cols-2">
                  <RankCard title="Top intelligences" :items="allIntelligences" :expanded="showAllIntelligences" all-label="All 8 intelligences" @toggle="showAllIntelligences = !showAllIntelligences" />
                  <RankCard title="Top interests" :items="allInterests" :expanded="showAllInterests" all-label="All 6 interest types" @toggle="showAllInterests = !showAllInterests" />
                </div>
              </div>
            </div>
          </section>

          <section v-else-if="view === 'career-profile'">
            <PageHeading eyebrow="My career profile" title="Career profile" copy="Your MI and RIASEC results, brought together in one practical view.">
              <Button variant="solid" label="Download PDF" :icon-left="Download" :disabled="!profile.pdf_url && !profile.report_name" @click="downloadProfile" />
            </PageHeading>
            <div class="grid gap-5 lg:grid-cols-[1.2fr_.8fr]">
              <article class="desk-card"><div class="desk-card-head"><h2 class="font-semibold">Profile summary</h2><Badge :label="profile.status || 'Pending'" :theme="profile.ready ? 'green' : 'amber'" /></div><div class="p-5 leading-6 text-ink-gray-7">{{ profile.description || 'Complete both assessments to generate your career profile.' }}</div></article>
              <article class="desk-card"><div class="desk-card-head"><h2 class="font-semibold">At a glance</h2></div><dl class="desk-kv p-5"><dt>Holland code</dt><dd>{{ holland.code || '—' }}</dd><dt>Interests</dt><dd>{{ holland.label || '—' }}</dd><dt>Top intelligence</dt><dd>{{ topIntelligences[0]?.name || '—' }}</dd><dt>Generated</dt><dd>{{ formatDate(profile.generated_on) || 'Pending' }}</dd></dl></article>
            </div>
            <div class="mt-6"><div class="desk-label mb-3">Streams worth exploring</div><div class="grid gap-4 md:grid-cols-2"><article v-for="stream in careerStreams" :key="stream.title" class="desk-card p-5"><h3 class="font-semibold">{{ stream.title }}</h3><p class="mt-1 text-p-sm leading-5 text-ink-gray-6">{{ stream.reason }}</p><div class="mt-3 flex flex-wrap gap-2"><Badge v-for="path in stream.paths" :key="path" :label="path" /></div></article></div></div>
          </section>

          <section v-else-if="view === 'navigator'">
            <PageHeading eyebrow="My navigator" title="Your career navigator" copy="Understand your results and decide what to explore next."><Button variant="solid" label="Book a session" :icon-left="CalendarPlus" @click="go('sessions')" /></PageHeading>
            <article v-if="data.navigator" class="desk-card p-5"><div class="flex flex-wrap items-start gap-4"><Avatar :label="navigatorName" size="2xl" theme="violet" /><div class="min-w-0 flex-1"><div class="flex items-center gap-2"><h2 class="text-lg font-semibold">{{ navigatorName }}</h2><Badge label="Verified volunteer" theme="green" /></div><p class="mt-1 text-ink-gray-5">Career navigator · assigned {{ formatDate(data.navigator.assignment?.assigned_on) }}</p><p class="mt-4 leading-6 text-ink-gray-7">{{ navigatorBio }}</p><div class="mt-4 flex gap-2"><Button v-if="data.navigator.email" variant="solid" label="Send message" :icon-left="Mail" @click="messageNavigator" /><Button label="View sessions" @click="go('sessions')" /></div></div></div></article>
            <article v-else class="desk-card p-8 text-center text-ink-gray-6">Your navigator has not been assigned yet.</article>
            <div v-if="data.navigator" class="mt-5 grid gap-5 lg:grid-cols-2"><article class="desk-card"><div class="desk-card-head"><h2 class="font-semibold">Quick facts</h2></div><dl class="desk-kv p-5"><dt>Based in</dt><dd>{{ data.navigator.city || 'Not specified' }}</dd><dt>Speaks</dt><dd>{{ data.navigator.languages || 'Not specified' }}</dd><dt>Experience</dt><dd>{{ data.navigator.years_of_experience ? `${data.navigator.years_of_experience} years` : 'Not specified' }}</dd><dt>Availability</dt><dd>{{ data.navigator.availability || 'By appointment' }}</dd></dl></article><article class="desk-card"><div class="desk-card-head"><h2 class="font-semibold">Background</h2></div><dl class="desk-kv p-5"><dt>Qualification</dt><dd>{{ data.navigator.qualification || '—' }}</dd><dt>Specialisation</dt><dd>{{ data.navigator.specialization || 'Student career guidance' }}</dd><dt>Students guided</dt><dd>{{ data.navigator.students_guided || 0 }}</dd><dt>Status</dt><dd><Badge label="Verified by JCNP" theme="green" /></dd></dl></article></div>
          </section>

          <section v-else-if="view === 'sessions'">
            <PageHeading eyebrow="My sessions" title="Counselling sessions" copy="Propose, accept and track sessions with your assigned Navigator."><div class="flex flex-wrap gap-2"><Button label="Calendar" :icon-left="CalendarDays" @click="openSessionCalendar" /><Button variant="solid" label="Propose session" :icon-left="CalendarPlus" @click="openSessionDialog" /></div></PageHeading>
            <div class="desk-card overflow-hidden"><div class="desk-card-head"><h2 class="font-semibold">Session history</h2><Badge :label="`${sessions.length} total`" /></div><div v-if="!sessions.length" class="p-10 text-center text-ink-gray-5">No sessions yet. Propose your first session.</div><div v-for="session in sessions" :key="session.name" class="desk-table-row jcnp-session-row grid-cols-[minmax(0,1fr)_130px_auto] gap-4 py-3"><div><div class="text-p-base-medium">{{ formatDateTime(session.session_date) }}</div><div class="text-p-sm text-ink-gray-5">{{ session.session_mode || 'Online' }} · {{ session.proposed_by ? `Proposed by ${session.proposed_by}` : 'Scheduled' }}</div></div><Badge :label="session.status || 'Scheduled'" :theme="statusTheme(session.status)" /><div class="flex flex-wrap gap-2"><template v-if="session.status === 'Proposed' && session.proposed_by === 'Navigator'"><Button label="Accept" variant="solid" theme="green" @click="respondSession(session, 'accept')" /><Button label="Decline" @click="respondSession(session, 'decline')" /></template><Button v-else-if="session.status === 'Proposed'" label="Cancel" @click="respondSession(session, 'cancel')" /><Button v-if="isActiveSession(session)" label="Reschedule" @click="openRescheduleDialog(session)" /><Button v-if="session.status === 'Completed'" label="Edit log" @click="openStudentLogDialog(session)" /></div></div></div>
          </section>

          <section v-else-if="view === 'account'">
            <PageHeading eyebrow="My account" title="Student account" copy="Registration and programme access details linked to your account." />
            <div class="grid gap-5 lg:grid-cols-2"><article class="desk-card"><div class="desk-card-head"><h2 class="font-semibold">Student details</h2><Badge :label="student.status || 'Active'" theme="green" /></div><dl class="desk-kv p-5"><dt>Student ID</dt><dd>{{ student.name || '—' }}</dd><dt>Name</dt><dd>{{ studentName }}</dd><dt>Class</dt><dd>{{ student.class ? `Class ${student.class}` : 'Not specified' }}</dd><dt>School</dt><dd>{{ student.school || 'Not specified' }}</dd><dt>City</dt><dd>{{ student.city || 'Not specified' }}</dd><dt>Email</dt><dd>{{ student.email || 'Not specified' }}</dd><dt>Phone</dt><dd>{{ student.phone || 'Not specified' }}</dd></dl></article><article class="desk-card"><div class="desk-card-head"><h2 class="font-semibold">Programme access</h2></div><dl class="desk-kv p-5"><dt>Account type</dt><dd>Student</dd><dt>Parent profile</dt><dd>{{ student.parent_profile || 'Not linked' }}</dd><dt>MI Assessment</dt><dd><Badge :label="progress.mi?.status || 'Not Started'" :theme="progress.mi?.status === 'Completed' ? 'green' : 'amber'" /></dd><dt>RIASEC Assessment</dt><dd><Badge :label="progress.riasec?.status || 'Not Started'" :theme="progress.riasec?.status === 'Completed' ? 'green' : 'amber'" /></dd><dt>Career profile</dt><dd><Badge :label="profile.status || 'Pending'" :theme="profile.ready ? 'green' : 'amber'" /></dd><dt>Enrolled on</dt><dd>{{ formatDate(student.creation) || '—' }}</dd></dl></article></div>
          </section>

          <section v-else-if="view === 'help'">
            <PageHeading eyebrow="Support" title="Help & FAQ" copy="Common questions about assessments, profiles and Navigator sessions." />
            <div class="desk-card divide-y divide-outline-gray-2"><details v-for="item in faqs" :key="item.question" class="group p-5"><summary class="flex cursor-pointer list-none items-center font-medium"><HelpCircle class="mr-3 size-4 text-ink-gray-5" />{{ item.question }}<ChevronDown class="ml-auto size-4 transition group-open:rotate-180" /></summary><p class="ml-7 mt-3 max-w-3xl leading-6 text-ink-gray-6">{{ item.answer }}</p></details></div>
          </section>
        </template>
      </main>
    </div>
  </div>

  <Dialog v-model:open="sessionDialog" :title="reschedulingSession ? 'Reschedule session' : 'Propose a session'" size="md">
    <template #default><div class="space-y-4"><FormControl v-model="sessionForm.session_date" type="datetime" label="Date and time" variant="outline" required /><FormControl v-model="sessionForm.session_mode" type="select" label="Session mode" variant="outline" :options="sessionModes" required /><FormControl v-model="sessionForm.student_questions" type="textarea" label="Questions or topics" variant="outline" /></div></template>
    <template #actions="{ close }"><div class="flex justify-end gap-2"><Button label="Cancel" @click="close" /><Button variant="solid" :label="reschedulingSession ? 'Send new time' : 'Send proposal'" :loading="savingSession" @click="saveSessionProposal" /></div></template>
  </Dialog>

  <Dialog v-model:open="studentLogDialog" title="Edit session log" size="lg">
    <template #default><div class="space-y-4"><FormControl v-model="studentLogForm.session_date" type="datetime" label="Session date and time" variant="outline" required /><FormControl v-model="studentLogForm.session_mode" type="select" label="Session mode" variant="outline" :options="sessionModes" required /><FormControl v-model="studentLogForm.discussion_notes" type="textarea" label="Discussion notes" variant="outline" required /><FormControl v-model="studentLogForm.action_items" type="textarea" label="Action items" variant="outline" /><FormControl v-model="studentLogForm.student_questions" type="textarea" label="Student questions" variant="outline" /></div></template>
    <template #actions="{ close }"><div class="flex justify-end gap-2"><Button label="Cancel" @click="close" /><Button variant="solid" label="Update log" :loading="savingStudentLog" @click="saveStudentLog" /></div></template>
  </Dialog>

  <Dialog v-model:open="searchDialog" title="Search student portal" size="md">
    <template #default>
      <div>
        <FormControl ref="searchInput" v-model="searchQuery" label="Search" placeholder="Search pages and assessments..." variant="outline" :icon-left="Search" />
        <div class="mt-4 max-h-72 space-y-1 overflow-auto">
          <button v-for="item in searchResults" :key="item.key" class="desk-nav" @click="openSearchResult(item)">
            <component :is="item.icon" class="size-4 text-ink-gray-5" />
            <span>{{ item.label }}</span><ArrowRight class="ml-auto size-4 text-ink-gray-4" />
          </button>
          <div v-if="!searchResults.length" class="py-8 text-center text-ink-gray-5">No matching page found.</div>
        </div>
      </div>
    </template>
  </Dialog>

  <Dialog v-model:open="notificationDialog" title="Notifications" size="md">
    <template #default>
      <div v-if="!portalNotifications.length" class="py-10 text-center"><Bell class="mx-auto size-7 text-ink-gray-4" /><p class="mt-3 text-ink-gray-5">You are all caught up.</p></div>
      <div v-else class="max-h-80 divide-y divide-outline-gray-1 overflow-auto">
        <button v-for="item in portalNotifications" :key="item.name" class="flex w-full gap-3 py-3 text-left" @click="openNotification(item)">
          <span class="mt-1 size-2 shrink-0 rounded-full" :class="item.read ? 'bg-surface-gray-3' : 'bg-surface-blue-2'"></span>
          <span><strong class="block text-p-base-medium">{{ item.subject || 'JCNP update' }}</strong><span class="mt-1 block text-p-sm text-ink-gray-5">{{ item.email_content || item.message || 'Open to view details' }}</span></span>
        </button>
      </div>
    </template>
    <template #actions="{ close }"><div class="flex justify-end gap-2"><Button label="Close" @click="close" /><Button v-if="unreadNotifications.length" variant="solid" label="Mark all as read" @click="markNotificationsRead" /></div></template>
  </Dialog>
</template>

<script setup>
import { computed, defineComponent, h, onBeforeUnmount, onMounted, ref } from 'vue'
import { Avatar, Badge, Button, Dialog, FormControl, LoadingIndicator, Progress, ToastProvider, toast } from 'frappe-ui'
import { AlertCircle, ArrowRight, Bell, BookOpenCheck, BriefcaseBusiness, CalendarDays, CalendarPlus, Check, ChevronDown, CircleHelp, Download, GraduationCap, HelpCircle, Home, LogOut, Mail, Menu, Monitor, RefreshCw, Search, UserRound, UsersRound, X } from 'lucide-vue-next'
import AssessmentView from '@/components/AssessmentView.vue'
import { call } from '@/utils/api'

const PageHeading = defineComponent({
  props: { eyebrow: String, title: String, copy: String },
  setup(props, { slots }) {
    return () => h('div', { class: 'desk-page-head' }, [
      h('div', {}, [h('div', { class: 'desk-label' }, props.eyebrow), h('h1', { class: 'desk-page-title mt-1' }, props.title), h('p', { class: 'mt-1 max-w-2xl text-ink-gray-6' }, props.copy)]),
      h('div', { class: 'flex flex-wrap gap-2' }, [h(Button, { label: unreadNotifications.value.length ? `Notifications (${unreadNotifications.value.length})` : 'Notifications', iconLeft: Bell, onClick: () => { notificationDialog.value = true } }), ...(slots.default?.() || [])]),
    ])
  },
})

const RankCard = defineComponent({
  props: { title: String, items: Array, expanded: Boolean, allLabel: String },
  emits: ['toggle'],
  setup(props, { emit }) {
    return () => h('article', { class: 'desk-card overflow-hidden' }, [
      h('div', { class: 'desk-card-head' }, h('h3', { class: 'font-semibold' }, props.title)),
      h('div', { class: 'divide-y divide-outline-gray-1 px-4' }, (props.items || []).length ? (props.expanded ? props.items : props.items.slice(0, 3)).map((item, index) => h('div', { class: 'py-3' }, [
        h('div', { class: 'flex items-center gap-2' }, [h('span', { class: 'font-medium' }, item.name), h(Badge, { label: index ? `#${index + 1}` : 'Top', theme: index ? 'gray' : 'green' }), h('span', { class: 'ml-auto text-p-sm text-ink-gray-6' }, `${Math.round(Number(item.percentage) || 0)}%`)]),
        h(Progress, { class: 'mt-2', value: Number(item.percentage) || 0, size: 'md' }),
      ])) : h('div', { class: 'py-6 text-center text-ink-gray-5' }, 'Complete the assessment to see results.')),
      (props.items || []).length > 3 ? h('button', {
        type: 'button',
        class: 'flex w-full items-center gap-2 border-0 border-t border-solid border-outline-gray-1 bg-white px-4 py-3 text-left text-p-sm font-medium text-ink-gray-7 hover:bg-surface-gray-1',
        onClick: () => emit('toggle'),
      }, [props.expanded ? 'Show top 3' : props.allLabel, h('span', { class: props.expanded ? 'rotate-90' : '' }, '›')]) : null,
    ])
  },
})

const data = ref(null)
const loading = ref(false)
const error = ref('')
const view = ref('home')
const mobileMenu = ref(false)
const sessionDialog = ref(false)
const searchDialog = ref(false)
const notificationDialog = ref(false)
const showAllIntelligences = ref(false)
const showAllInterests = ref(false)
const searchQuery = ref('')
const savingSession = ref(false)
const reschedulingSession = ref(null)
const studentLogDialog = ref(false)
const savingStudentLog = ref(false)
const editingStudentLog = ref(null)
const studentLogForm = ref({ session_date: '', session_mode: 'Online', discussion_notes: '', action_items: '', student_questions: '' })
const sessionForm = ref({ session_date: '', session_mode: 'Online', student_questions: '' })
const sessionModes = ['Online', 'Video Call', 'Phone', 'Offline']

const primaryNav = [
  { key: 'home', label: 'Home', icon: Home },
  { key: 'mi', label: 'MI Assessment', icon: GraduationCap, badge: '1' },
  { key: 'riasec', label: 'RIASEC Assessment', icon: BookOpenCheck, badge: '2' },
  { key: 'career-profile', label: 'My Career Profile', icon: BriefcaseBusiness },
  { key: 'navigator', label: 'My Navigator', icon: UsersRound },
  { key: 'sessions', label: 'My Sessions', icon: CalendarDays },
]
const secondaryNav = [{ key: 'account', label: 'My Account', icon: UserRound }, { key: 'help', label: 'Help', icon: CircleHelp }]
const pageTitles = { home: 'Home', 'career-profile': 'Career Profile', navigator: 'My Navigator', sessions: 'My Sessions', account: 'My Account', help: 'Help' }
const sidebarLabels = { home: 'Home', mi: 'MI Assessment', riasec: 'RIASEC Assessment', 'career-profile': 'My Career Profile', navigator: 'My Navigator', sessions: 'My Sessions', account: 'My Account', help: 'Help' }
const currentPath = window.location.pathname
const routeAssessmentType = currentPath.startsWith('/desk/student-mi-assessment')
  ? 'mi'
  : currentPath.startsWith('/desk/student-riasec-assessment')
    ? 'riasec'
    : ''
const isDeskPage = [
  '/desk/student-dashboard',
  '/app/student-dashboard',
  '/desk/student-mi-assessment',
  '/desk/student-riasec-assessment',
].some(path => currentPath.startsWith(path))
const assessmentType = computed(() => {
  if (routeAssessmentType) return routeAssessmentType
  if (currentPath.startsWith('/mi-assessment')) return 'mi'
  if (currentPath.startsWith('/riasec-assessment')) return 'riasec'
  return isDeskPage && ['mi', 'riasec'].includes(view.value) ? view.value : ''
})
const currentTitle = computed(() => assessmentType.value === 'mi' ? 'MI Assessment' : assessmentType.value === 'riasec' ? 'RIASEC Assessment' : pageTitles[view.value] || 'Home')
const student = computed(() => data.value?.student || {})
const studentName = computed(() => student.value.full_name || 'Student')
const firstName = computed(() => studentName.value.trim().split(/\s+/)[0])
const studentSubtitle = computed(() => student.value.class ? `Student · Class ${student.value.class}` : 'Student')
const progress = computed(() => data.value?.assessment_progress || {})
const holland = computed(() => data.value?.holland_code || {})
const profile = computed(() => data.value?.career_profile || {})
const allIntelligences = computed(() => data.value?.intelligences || data.value?.top_intelligences || [])
const allInterests = computed(() => data.value?.interests || data.value?.top_interests || [])
const topIntelligences = computed(() => data.value?.top_intelligences || [])
const topInterests = computed(() => data.value?.top_interests || [])
const sessions = computed(() => data.value?.sessions || [])
const portalNotifications = computed(() => data.value?.notifications || [])
const unreadNotifications = computed(() => portalNotifications.value.filter(item => !item.read))
const searchResults = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()
  const items = [...primaryNav, ...secondaryNav]
  return query ? items.filter(item => item.label.toLowerCase().includes(query)) : items
})
const navigatorName = computed(() => [data.value?.navigator?.navigator_name, data.value?.navigator?.navigator_last_name].filter(Boolean).join(' '))
const navigatorBio = computed(() => `${navigatorName.value} is your assigned JCNP career navigator${data.value?.navigator?.specialization ? `, specialising in ${data.value.navigator.specialization}` : ''}.`)
const welcomeMessage = computed(() => progress.value.mi?.status === 'Completed' && progress.value.riasec?.status === 'Completed' ? 'Both assessments are complete. Your profile is ready for discussion with your Navigator.' : 'Complete your assessments to build your career profile.')

const streamMap = {
  Realistic: ['Health, sport & physical wellbeing', ['Physiotherapy', 'Sports science', 'Allied health']],
  Investigative: ['Research & applied sciences', ['Life sciences', 'Data research', 'Engineering']],
  Artistic: ['Design, media & creative expression', ['Visual design', 'Media', 'UX design']],
  Social: ['People & social impact', ['Psychology', 'Teaching', 'Social work']],
  Enterprising: ['Business & leadership', ['Management', 'Entrepreneurship', 'Marketing']],
  Conventional: ['Finance & systems', ['Accounting', 'Banking', 'Operations']],
}
const careerStreams = computed(() => topInterests.value.slice(0, 4).map((item) => ({ title: streamMap[item.name]?.[0] || item.name, paths: streamMap[item.name]?.[1] || [], reason: `${item.name} is one of your leading interests at ${Math.round(Number(item.percentage) || 0)}%.` })))
const faqs = [
  { question: 'Who can see my results?', answer: 'You, your parent or guardian, the programme coordinator and your assigned Navigator according to the consent provided.' },
  { question: 'Do these results decide my career?', answer: 'No. MI and RIASEC describe current preferences and interests. They are conversation tools, not final decisions.' },
  { question: 'How do I get help?', answer: 'Use My Navigator after assignment, or contact the JCNP programme coordinator.' },
]

function go(key) {
  if (isDeskPage) {
    if (key === 'mi' || key === 'riasec') {
      const route = key === 'mi' ? 'student-mi-assessment' : 'student-riasec-assessment'
      if (globalThis.frappe?.set_route) return globalThis.frappe.set_route(route)
      return window.location.assign(`/desk/${route}`)
    }
    if (routeAssessmentType) return window.location.assign(`/desk/student-dashboard#${key}`)
    view.value = [...primaryNav, ...secondaryNav].some(item => item.key === key) ? key : 'home'
    updateDeskSidebarActive()
    mobileMenu.value = false
    if (window.location.hash !== `#${view.value}`) history.pushState(null, '', `#${view.value}`)
    window.scrollTo({ top: 0, behavior: 'smooth' })
    return
  }
  if (key === 'mi') return window.location.assign('/mi-assessment')
  if (key === 'riasec') return window.location.assign('/riasec-assessment')
  if (assessmentType.value) return window.location.assign(`/student-dashboard#${key}`)
  view.value = pageTitles[key] ? key : 'home'
  mobileMenu.value = false
  if (window.location.hash !== `#${view.value}`) history.pushState(null, '', `#${view.value}`)
  window.scrollTo({ top: 0, behavior: 'smooth' })
}
function syncHash() {
  const key = window.location.hash.slice(1) || new URLSearchParams(window.location.search).get('view') || ''
  if (isDeskPage) view.value = [...primaryNav, ...secondaryNav].some(item => item.key === key) ? key : 'home'
  else if (assessmentType.value) view.value = assessmentType.value
  else view.value = pageTitles[key] ? key : 'home'
  updateDeskSidebarActive()
}
function updateDeskSidebarActive() {
  if (!isDeskPage) return

  const applyActiveState = () => {
    document.querySelectorAll('.body-sidebar .standard-sidebar-item.active-sidebar')
      .forEach(item => item.classList.remove('active-sidebar'))

    const activeKey = routeAssessmentType || view.value || 'home'
    const activeLabel = sidebarLabels[activeKey]
    const activeItem = [...document.querySelectorAll('.body-sidebar .sidebar-item-container')]
      .find(item => item.getAttribute('item-name') === activeLabel)
      ?.querySelector(':scope > .standard-sidebar-item')
    activeItem?.classList.add('active-sidebar')
  }

  applyActiveState()
  requestAnimationFrame(applyActiveState)
  setTimeout(applyActiveState, 150)
}
function formatDate(value) { if (!value) return ''; const date = new Date(String(value).replace(' ', 'T')); return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) }
function formatDateTime(value) { if (!value) return 'Date not set'; const date = new Date(String(value).replace(' ', 'T')); return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString(undefined, { day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' }) }
function score(item) { return item ? `${Math.round(Number(item.percentage) || 0)}% score` : 'Pending' }
function stepDescription(step) { if (step.key === 'registration') return formatDate(student.value.creation) ? `Confirmed ${formatDate(student.value.creation)}` : 'Confirmed'; if (step.key === 'mi' || step.key === 'riasec') return `${step.question_count || 0} questions · ${step.status || 'Not Started'}`; if (step.key === 'navigator') return navigatorName.value || 'Waiting for assignment'; if (step.key === 'first_session') return sessions.value[0] ? `${sessions.value[0].status} · ${formatDate(sessions.value[0].session_date)}` : 'Not scheduled'; return step.complete ? 'Ready' : 'Pending' }
function stepAction(step) { if (step.key === 'mi') return { label: step.complete ? 'View results' : 'Start', run: () => go('mi') }; if (step.key === 'riasec') return { label: step.complete ? 'View results' : 'Start', run: () => go('riasec') }; if (step.key === 'career_profile') return { label: 'Open', run: () => go('career-profile') }; if (step.key === 'navigator') return { label: 'Contact', run: () => go('navigator') }; if (step.key === 'first_session') return { label: 'View', run: () => go('sessions') }; return null }
function statusTheme(status) { return status === 'Completed' || status === 'Confirmed' ? 'green' : status === 'Declined' || status === 'Cancelled' ? 'red' : 'amber' }

async function loadDashboard() {
  loading.value = true; error.value = ''
  try { data.value = await call('jcnp_management.api.get_student_dashboard') }
  catch (e) { error.value = e?.messages?.join(' ') || e?.message || 'Please refresh and try again.' }
  finally { loading.value = false }
}
function openSearchResult(item) { searchDialog.value = false; searchQuery.value = ''; go(item.key) }
function openNotification(item) { notificationDialog.value = false; if (item.link) window.location.href = item.link; else go('sessions') }
async function markNotificationsRead() {
  try {
    await call('jcnp_management.api.mark_portal_notifications_read', { notifications: unreadNotifications.value.map(item => item.name) })
    data.value.notifications = portalNotifications.value.map(item => ({ ...item, read: 1 }))
    toast.success('Notifications marked as read.')
  } catch (e) { toast.error('Notifications update nahi hue.') }
}
function openSessionDialog() {
  if (!data.value?.navigator) return toast.warning('A Navigator must be assigned first.')
  if (sessions.value.some((item) => ['Proposed', 'Confirmed', 'Scheduled', 'In Progress'].includes(item.status))) return toast.warning('Complete or cancel the active session first.')
  reschedulingSession.value = null
  const tomorrow = new Date(Date.now() + 86400000); sessionForm.value.session_date = new Date(tomorrow.getTime() - tomorrow.getTimezoneOffset() * 60000).toISOString().slice(0, 16); sessionDialog.value = true
}
function isActiveSession(session) { return ['Proposed', 'Confirmed', 'Scheduled', 'In Progress'].includes(session.status) }
function dateTimeInputValue(value) {
  const date = new Date(String(value || '').replace(' ', 'T'))
  return Number.isNaN(date.getTime()) ? '' : new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}
function openSessionCalendar() { window.location.assign('/desk/navigation-session/view/calendar/default') }
function openStudentLogDialog(session) {
  editingStudentLog.value = session
  studentLogForm.value = { session_date: dateTimeInputValue(session.session_date), session_mode: session.session_mode || 'Online', discussion_notes: String(session.discussion_notes || '').replace(/<[^>]*>/g, '').trim(), action_items: session.action_items || '', student_questions: session.student_questions || '' }
  studentLogDialog.value = true
}
async function saveStudentLog() {
  if (!editingStudentLog.value) return
  savingStudentLog.value = true
  try {
    await call('jcnp_management.api.save_student_session_log', { session: editingStudentLog.value.name, ...studentLogForm.value })
    toast.success('Session log updated.')
    studentLogDialog.value = false
    await loadDashboard()
  } catch (e) { toast.error(e?.message || 'Could not update session log.') }
  finally { savingStudentLog.value = false }
}
function openRescheduleDialog(session) {
  reschedulingSession.value = session
  const current = new Date(String(session.session_date).replace(' ', 'T'))
  const next = current > new Date() ? current : new Date(Date.now() + 86400000)
  sessionForm.value = { session_date: new Date(next.getTime() - next.getTimezoneOffset() * 60000).toISOString().slice(0, 16), session_mode: session.session_mode || 'Online', student_questions: session.student_questions || '' }
  sessionDialog.value = true
}
async function proposeSession() { savingSession.value = true; try { await call('jcnp_management.api.propose_student_session', sessionForm.value); toast.success('Session proposal sent.'); sessionDialog.value = false; await loadDashboard() } catch (e) { toast.error(e?.message || 'Could not send proposal.') } finally { savingSession.value = false } }
async function saveSessionProposal() {
  if (!reschedulingSession.value) return proposeSession()
  savingSession.value = true
  try {
    await call('jcnp_management.api.reschedule_student_session', { session: reschedulingSession.value.name, session_date: sessionForm.value.session_date, session_mode: sessionForm.value.session_mode })
    toast.success('New session time proposed.')
    sessionDialog.value = false
    reschedulingSession.value = null
    await loadDashboard()
  } catch (e) { toast.error(e?.message || 'Could not reschedule session.') }
  finally { savingSession.value = false }
}
function confirmAction(message) { return new Promise((resolve) => frappe.confirm(message, () => resolve(true), () => resolve(false))) }
async function respondSession(session, action) { if (!await confirmAction(`Are you sure you want to ${action} this session?`)) return; try { await call('jcnp_management.api.respond_student_session', { session: session.name, action }); toast.success('Session updated.'); await loadDashboard() } catch (e) { toast.error(e?.message || 'Could not update session.') } }
function messageNavigator() { window.location.href = `mailto:${data.value.navigator.email}?subject=${encodeURIComponent('JCNP student portal message')}` }
function downloadProfile() {
  if (profile.value.pdf_url) return window.location.assign(profile.value.pdf_url)
  if (profile.value.report_name) window.open(`/printview?doctype=Career%20Report&name=${encodeURIComponent(profile.value.report_name)}&format=Standard&no_letterhead=0`, '_blank', 'noopener')
}
async function logout() { if (!await confirmAction('Are you sure you want to log out?')) return; try { await call('logout') } finally { window.location.href = '/jcnp-login' } }

onMounted(() => { syncHash(); window.addEventListener('hashchange', syncHash); loadDashboard() })
onBeforeUnmount(() => window.removeEventListener('hashchange', syncHash))
</script>
