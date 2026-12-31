<script setup>
import { ref, computed, watchEffect, onMounted } from "vue";
import {
  Activity,
  ScanLine,
  Database,
  Code2,
  Workflow,
  Network,
  History,
  Wrench,
  Sparkles,
  FileText,
  ListChecks,
  Settings,
  Sun,
  Moon,
  Menu,
  X,
  LogOut,
  Globe,
  Folder,
  GitBranch,
  ArrowUpRight,
  ShieldCheck,
  CheckCircle,
  Clock,
  AlertTriangle,
  Plus,
  Bell,
  Search,
  ChevronRight,
} from "lucide-vue-next";
const ar = ref(localStorage.lang !== "en"),
  dark = ref(localStorage.theme === "dark"),
  t = (a, b) => (ar.value ? a : b);
watchEffect(() => {
  document.documentElement.dir = ar.value ? "rtl" : "ltr";
  document.documentElement.lang = localStorage.lang = t("ar", "en");
  document.documentElement.dataset.theme = localStorage.theme = dark.value
    ? "dark"
    : "light";
});
const pages = [
  [Activity, "نبض الأعمال", "Business pulse"],
  [ScanLine, "الفحص الذكي", "Smart scan"],
  [ListChecks, "مركز المتابعة", "Tracker"],
  [Database, "أشعة البيانات", "Data X-Ray"],
  [Code2, "أشعة الكود", "Code X-Ray"],
  [Workflow, "مختبر المنطق", "Logic lab"],
  [Network, "خريطة الأثر", "Impact map"],
  [History, "السجل الزمني", "Timeline"],
  [Wrench, "استوديو الإصلاح", "Fix studio"],
  [Sparkles, "المساعد الذكي", "AI assistant"],
  [FileText, "التقارير", "Reports"],
  [Settings, "الفريق والإعدادات", "Team & settings"],
  [Bell, "التنبيهات", "Alerts"],
  [Search, "بحث شامل", "Global search"],
];
const labels = {
  attachment: ["مرفق", "Attachment"],
  mixed: ["مصادر مشتركة", "Combined sources"],
  web: ["موقع", "Website"],
  repo: ["مستودع عام", "Public GitHub"],
  project: ["ملفات المشروع", "Project files"],
  data: ["بيانات", "Data"],
  code: ["كود", "Code"],
  logic: ["منطق", "Logic"],
  ux: ["تجربة المستخدم", "UX"],
  high: ["عالية", "High"],
  medium: ["متوسطة", "Medium"],
  low: ["منخفضة", "Low"],
  open: ["مفتوحة", "Open"],
  progress: ["قيد المعالجة", "In progress"],
  testing: ["بانتظار التحقق", "Testing"],
  verified: ["تم التحقق", "Verified"],
  running: ["جارٍ التحليل", "Analyzing"],
  failed: ["تعذّر التحليل", "Failed"],
  done: ["اكتمل التحليل", "Completed"],
  started: ["بدأ الفحص", "Scan started"],
  invite: ["دعوة", "Invite"],
  editor: ["محرر", "Editor"],
  viewer: ["مشاهد", "Viewer"],
  admin: ["مدير", "Admin"],
};
const l = (k) => (labels[k] ? t(...labels[k]) : k),
  states = ["open", "progress", "testing", "verified"],
  types = { web: Globe, repo: GitBranch, project: Folder };
const page = ref(0),
  menu = ref(false),
  db = ref(null),
  busy = ref(false),
  message = ref(""),
  mode = ref("login"),
  auth = ref({}),
  recovery = ref(""),
  job = ref(0),
  detail = ref(null),
  role = ref("editor"),
  invite = ref(""),
  secret = ref(""),
  otp = ref("");
const basket = ref(null),
  pending = ref(false),
  portion = ref(""),
  highOpen = ref(false);
const kind = ref("web"),
  target = ref(""),
  files = ref([]),
  preview = ref(null),
  label = ref(""),
  goal = ref(""),
  consent = ref(false),
  filter = ref(""),
  sev = ref(""),
  status = ref(""),
  question = ref(""),
  answer = ref(""),
  compare = ref(0),
  onlyLate = ref(false);
const chars = computed(
  () => preview.value?.docs.reduce((a, d) => a + d.text.length, 0) || 0,
);
const current = computed(() => db.value?.jobs.find((j) => j.id === job.value)),
  issues = computed(
    () => db.value?.issues.filter((i) => i.job === job.value) || [],
  ),
  coverage = computed(() => JSON.parse(current.value?.coverage || "{}")),
  readonly = computed(() => db.value?.role === "viewer");
const late = (i) =>
  i.state !== "verified" &&
  i.due &&
  i.due < new Date().toLocaleDateString("sv-SE");
const verified = computed(
  () => issues.value.filter((i) => i.state === "verified").length,
);
const list = computed(() =>
  issues.value.filter(
    (i) =>
      (!highOpen.value || i.state !== "verified") &&
      (!onlyLate.value || late(i)) &&
      (!sev.value || sev.value === i.severity) &&
      (!status.value || i.state === status.value) &&
      (![3, 4, 5].includes(page.value) ||
        i.category === ["data", "code", "logic"][page.value - 3]) &&
      [i.title, i.path, i.owner, i.id, i.quote, i.category]
        .join(" ")
        .toLowerCase()
        .includes(filter.value.toLowerCase()),
  ),
);
const metrics = computed(() => [
  [ListChecks, t("إجمالي النتائج", "Findings"), issues.value.length],
  [
    AlertTriangle,
    t("عالية غير مغلقة", "Open high priority"),
    issues.value.filter((i) => i.severity === "high" && i.state !== "verified")
      .length,
  ],
  [Clock, t("تجاوزت الموعد", "Overdue"), issues.value.filter(late).length],
  [CheckCircle, l("verified"), verified.value],
]);
const when = (n) => new Date(n * 1000).toLocaleString(t("ar", "en"));
function go(n) {
  if (n !== 1 && live.value) closeWindow();
  page.value = n;
  menu.value = false;
  filter.value = sev.value = status.value = "";
  onlyLate.value = false;
  highOpen.value = false;
  message.value = "";
  window.scrollTo(0, 0);
}
function selectJob(id) {
  job.value = id;
  answer.value = "";
  compare.value = 0;
  detail.value = null;
}
async function api(path, p) {
  const form = p instanceof FormData;
  const r = await fetch("/api/" + path, {
    method: p ? "POST" : "GET",
    headers: {
      "X-Xray": "1",
      ...(!form ? { "Content-Type": "application/json" } : {}),
    },
    body: form ? p : JSON.stringify(p),
  });
  if (!r.ok) {
    if (r.status === 401) db.value = null;
    throw Error(
      {
        401: "",
        403: t(
          "تحقق من بيانات الدخول والصلاحية ورمز التحقق",
          "Check credentials, permissions and OTP",
        ),
        409: t(
          "تعارض في البيانات. حدّث الصفحة أو غيّر الاسم",
          "Conflict. Refresh or choose another name",
        ),
        413: t("الملف كبير", "File too large"),
        422: t(
          "تعذرت قراءة المصدر. تحقق من الرابط العام أو نوع الملف وحجمه.",
          "Check the public URL, format and size.",
        ),
        429: t("حاول لاحقاً", "Try again later"),
        503: t("خدمة الذكاء الاصطناعي غير متاحة", "AI unavailable"),
      }[r.status] ?? t("راجع المدخلات وحاول مجددًا", "Check input and retry"),
    );
  }
  return await r.json();
}
async function act(fn) {
  if (busy.value) return;
  busy.value = true;
  message.value = "";
  try {
    await fn();
  } catch (e) {
    message.value = e.message;
  } finally {
    busy.value = false;
  }
}
async function reload() {
  db.value = await api("state");
  if (!current.value) selectJob(db.value.jobs[0]?.id || 0);
}
onMounted(() => {
  act(reload);
  setInterval(() => {
    if (!busy.value && db.value?.jobs.some((j) => j.status === "running"))
      act(reload);
  }, 2500);
});
function login() {
  act(async () => {
    recovery.value = (await api("auth/" + mode.value, auth.value)).recovery;
    auth.value = {};
    await reload();
  });
}
function bundle() {
  basket.value = preview.value;
  pending.value = true;
  source("project");
}
function restore() {
  preview.value = basket.value;
  basket.value = null;
  pending.value = false;
  kind.value = preview.value.kind;
}
const needLogin = ref(false),
  live = ref(false),
  openedTarget = ref(""),
  captured = ref(0);
async function closeWindow() {
  if (live.value) await api("guided/close", {}).catch(() => {});
  live.value = false;
  captured.value = 0;
}
function guidedAction(action) {
  act(async () => {
    if (action === "close") {
      await closeWindow();
      return;
    }
    const r = await api("guided/" + action, { target: target.value });
    if (r.opened) {
      live.value = true;
      openedTarget.value = target.value;
      needLogin.value = true;
      return;
    }
    if (r.waiting)
      throw Error(
        t(
          "أكمل الدخول ثم افتح الصفحة المطلوبة في التبويب الأصلي على نفس الموقع.",
          "Finish signing in and open the intended page on the original site and tab.",
        ),
      );
    if (r.empty)
      throw Error(
        t(
          "لم تظهر عناوين كافية. انتظر أو اختر صفحة أخرى.",
          "No readable labels yet. Wait or choose another page.",
        ),
      );
    if (r.occupied)
      throw Error(
        t(
          "توجد نافذة مشغولة. أغلقها ثم أعد المحاولة.",
          "Close the existing browser window and retry.",
        ),
      );
    if (!r.docs) {
      live.value = false;
      captured.value = 0;
      throw Error(
        t(
          "تعذر الاتصال بالنافذة. تحقق من تثبيت Edge أو Chrome ثم أعد فتحها.",
          "Browser unavailable. Check Edge or Chrome and reopen.",
        ),
      );
    }
    if (preview.value?.docs.some((d) => d.text === r.docs[0].text))
      throw Error(t("هذه العينة موجودة بالفعل", "Already captured"));
    r.docs[0].path += " #" + ++captured.value;
    if (preview.value) {
      preview.value.docs.push(r.docs[0]);
      preview.value.eligible++;
      consent.value = false;
    } else acceptPreview(r);
  });
}
function source(k) {
  closeWindow();
  needLogin.value = false;
  if (k === "mixed") k = "web";
  portion.value = "";
  kind.value = k;
  target.value = "";
  files.value = [];
  preview.value = null;
  consent.value = false;
  message.value = "";
}
function read() {
  act(async () => {
    const f = new FormData();
    f.append("kind", kind.value);
    f.append("focus", portion.value);
    f.append("target", target.value);
    for (const file of files.value)
      f.append("files", file, file.webkitRelativePath || file.name);
    const v = await api("preview", f);
    if (v.login) {
      needLogin.value = true;
      return;
    }
    acceptPreview(v);
  });
}
function acceptPreview(v) {
  if (pending.value) {
    const old = basket.value;
    const start = old.docs.length;
    preview.value = {
      kind: "mixed",
      docs: [
        ...old.docs,
        ...v.docs.map((d) => ({
          ...d,
          path: "[" + kind.value + " " + (start + 1) + "] " + d.path,
        })),
      ],
      eligible: old.eligible + v.eligible,
      revision: [old.revision, v.revision].filter(Boolean).join(","),
    };
    basket.value = null;
    pending.value = false;
  } else {
    preview.value = { ...v, kind: kind.value };
    label.value = (target.value || files.value[0]?.name || "").slice(0, 200);
  }
  consent.value = false;
}
const failure = computed(() => {
  const reason = db.value.events.find(e => e.job === job.value && e.action === "failed")?.note;
  const errors = {
    key: ["لم تقبل الخدمة المفتاح. أعد تشغيل الخادم بمفتاح صالح.", "Key rejected. Restart with a valid API key."],
    permission: ["راجع صلاحية استخدام النموذج في مشروع OpenAI.", "Check the project’s model permissions."],
    model: ["تحقق من اسم النموذج XR_MODEL وإتاحته.", "Check XR_MODEL and its availability."],
    quota: ["راجع الرصيد وحدود الطلبات قبل إعادة المحاولة.", "Check API quota and request limits before retrying."],
    network: ["تعذر الاتصال بخدمة التحليل. تحقق من الشبكة.", "Could not reach the AI service. Check connectivity."],
    evidence: ["تعذر التحقق من إجابة النموذج. جرّب عينة أصغر وأكثر تحديدًا.", "The response could not be validated. Try a smaller sample."],
    provider: ["لم تكتمل استجابة الخدمة. راجع إعدادات النموذج.", "Provider error. Check model settings."],
  };
  return t(...(errors[reason] || ["تعذر إكمال الفحص. راجع السجل.", "Review failed. Check the timeline."]));
});
function scan() {
  act(async () => {
    const v = preview.value;
    const r = await api("scan", {
      ...v,
      partial: v.docs.some((d) => d.partial) || v.docs.length < v.eligible,
      label: label.value,
      kind: v.kind,
      goal: goal.value,
      lang: t("ar", "en"),
      consent: consent.value,
    });
    source("web");
    goal.value = "";
    await reload();
    selectJob(r.id);
    go(0);
  });
}
const alerts = computed(
  () =>
    db.value?.issues.filter(
      (i) =>
        i.state !== "verified" &&
        (late(i) || i.owner === db.value.name || i.severity === "high"),
    ) || [],
);
const matches = computed(() =>
  db.value.issues.filter((i) =>
    [i.title, i.owner, i.path, i.quote, i.test, i.cause, "XR-" + i.id]
      .join(" ")
      .toLowerCase()
      .includes(filter.value.toLowerCase()),
  ),
);
const prior = computed(() =>
  db.value.issues.filter((i) => i.job === compare.value),
);
function repeated(i, group) {
  return group.some(
    (r) =>
      r.path === i.path && r.quote === i.quote && r.category === i.category,
  );
}
function attach(e) {
  const f = e.target.files[0];
  if (f)
    act(async () => {
      const form = new FormData();
      form.append("file", f);
      await api("attach/" + detail.value.id, form);
      await reload();
    });
}
function show(i) {
  detail.value = { ...i, note: "" };
}
function save() {
  act(async () => {
    await api("issues/" + detail.value.id, detail.value);
    await reload();
    detail.value = null;
  });
}
function ask() {
  act(async () => {
    answer.value = (
      await api("ask", {
        job: job.value,
        question: question.value,
        lang: t("ar", "en"),
      })
    ).answer;
  });
}
function print() {
  window.print();
}
function logout() {
  act(async () => {
    await closeWindow();
    await api("logout", {});
    location.reload();
  });
}
function inviteUser() {
  act(async () => {
    invite.value = (await api("invite", { role: role.value })).token;
    await reload();
  });
}
function enable() {
  act(async () => {
    const r = await api("otp", { secret: secret.value, code: otp.value });
    secret.value = r?.secret || "";
    await reload();
  });
}
</script>
<template>
  <div class="tools" :class="{ fixed: !db }">
    <button @click="ar = !ar">{{ t("EN", "عربي") }}</button><button
      aria-label="Theme"
      @click="dark = !dark"
    >
      <component :is="dark ? Sun : Moon" />
    </button>
  </div>
  <div v-if="message" role="alert" class="toast" @click="message = ''">
    {{ message }} ×
  </div>
  <div v-if="busy" class="loading"></div>
  <div v-if="!db" class="login">
    <section class="intro">
      <div class="brand"><ScanLine /> Business X-Ray <em>AI</em></div>
      <div>
        <small>{{
          t("المصدر · الدليل · القرار", "SOURCE · EVIDENCE · ACTION")
        }}</small>
        <h1>
          {{
            t(
              "ماذا تخفي بيانات أعمالك؟",
              "What’s hiding in your business data?",
            )
          }}
        </h1>
        <p>
          {{
            t(
              "راجع موقعك أو مشروعك، وافتح الدليل وراء كل نتيجة، وتابع الإصلاح حتى التحقق.",
              "Review a site or project, inspect the evidence and track fixes through verification.",
            )
          }}
        </p>
      </div>
      <span>Ehsas Al Azazy &nbsp; / &nbsp; Business X-Ray</span>
    </section>
    <form @submit.prevent="login" class="entry">
      <h2>
        {{
          mode === "login"
            ? t("تسجيل الدخول", "Sign in")
            : mode === "register"
              ? t("إنشاء حساب", "Create account")
              : t("استعادة الحساب", "Recover account")
        }}
      </h2>
      <input
        required
        minlength="2"
        v-model="auth.name"
        :placeholder="t('اسم المستخدم', 'Username')"
      />
      <input
        required
        minlength="10"
        type="password"
        v-model="auth.password"
        :placeholder="
          t(
            'كلمة المرور · 10 أحرف على الأقل',
            'Password · 10 characters minimum',
          )
        "
      />
      <template v-if="mode === 'register'"
        ><input
          v-model="auth.invite"
          :placeholder="
            t('رمز دعوة للانضمام إلى شركة', 'Invite to join a team')
          " /><template v-if="!auth.invite"
          ><input
            required
            v-model="auth.company"
            :placeholder="
              t('اسم مساحة العمل الجديدة', 'New workspace')
            " /><input
            type="password"
            v-model="auth.key"
            :placeholder="
              t('مفتاح التسجيل إن وجد', 'Signup key if configured')
            " /></template
      ></template>
      <input
        v-else
        v-model="auth.code"
        :placeholder="
          mode === 'reset'
            ? t(
                'رمز الاستعادة · سيعاد ضبط التحقق الثنائي',
                'Recovery key · resets 2FA',
              )
            : t('رمز التحقق إن كان مفعلاً', 'OTP if enabled')
        "
      />
      <button class="primary" :disabled="busy">
        {{ t("متابعة", "Continue") }} <ArrowUpRight />
      </button>
      <button
        type="button"
        @click="
          mode = mode === 'login' ? 'register' : 'login';
          auth = {};
        "
      >
        {{
          mode === "login"
            ? t("إنشاء حساب", "Create account")
            : t("تسجيل الدخول", "Sign in")
        }}</button><button
        v-if="mode === 'login'"
        type="button"
        @click="
          mode = 'reset';
          auth = {};
        "
      >
        {{ t("نسيت كلمة المرور؟", "Forgot password?") }}
      </button>
    </form>
  </div>
  <template v-else>
    <div v-if="menu" class="shade" @click="menu = false"></div>
    <aside :class="{ shown: menu }">
      <div class="brand"><ScanLine /> Business X-Ray <em>AI</em></div>
      <small>{{ db.org }}</small>
      <nav>
        <button
          v-for="(p, k) in pages"
          :key="k"
          :class="{ active: k === page }"
          @click="go(k)"
        >
          <component :is="p[0]" />{{ p[ar ? 1 : 2] }}
          <b v-if="k === 2 && issues.length">{{ issues.length }}</b>
        </button>
      </nav>
      <button @click="logout">
        <LogOut /> {{ db.name }} · {{ t("خروج", "Sign out") }}
      </button>
    </aside>
    <main>
      <header>
        <button class="burger" aria-label="Menu" @click="menu = true">
          <Menu /></button
        ><strong>{{ pages[page][ar ? 1 : 2] }}</strong
        ><select
          v-if="current"
          :value="job"
          @change="selectJob(+$event.target.value)"
        >
          <option v-for="j in db.jobs" :value="j.id">
            #{{ j.id }} · {{ j.label }}
          </option>
        </select>
      </header>
      <div class="content">
        <section v-if="recovery" class="notice">
          <b>{{
            t(
              "احفظ رمز الاستعادة الآن في مكان آمن. لن يظهر مرة أخرى.",
              "Save this recovery key securely now. It appears once.",
            )
          }}</b><code>{{ recovery }}</code
          ><button @click="recovery = ''">{{ t("حفظته", "Saved") }}</button>
        </section>
        <div class="row heading">
          <div>
            <small
              >BUSINESS X-RAY &nbsp; / &nbsp;
              {{ String(page + 1).padStart(2, "0") }}</small
            >
            <h1>{{ pages[page][ar ? 1 : 2] }}</h1>
          </div>
          <button class="primary" v-if="page !== 1 && !readonly" @click="go(1)">
            <Plus />{{ t("فحص جديد", "New scan") }}
          </button>
        </div>
        <section class="notice" v-if="!db.ai && [0, 1, 9].includes(page)">
          {{
            t(
              "المعاينة متاحة. لتفعيل التحليل أعد تشغيل start-guided.ps1 مع ‎-EnableAI ثم أدخل المفتاح في PowerShell.",
              "Preview only. Restart start-guided.ps1 with -EnableAI to enter the API key in PowerShell.",
            )
          }}
        </section>
        <template v-if="page === 1">
          <section v-if="readonly">
            {{ t("تحتاج صلاحية محرر", "Editor access required") }}
          </section>
          <section v-else class="stack">
            <h2>{{ t("اختر مصدر المراجعة", "Select a review source") }}</h2>
            <div v-if="!preview && !live" class="choices">
              <button
                v-for="(icon, k) in types"
                :class="{ selected: k === kind }"
                @click="source(k)"
              >
                <component :is="icon" />{{ l(k) }}
              </button>
            </div>
            <section
              v-if="
                kind === 'web' && (needLogin || db.guided) && (!preview || live)
              "
              class="stack notice"
            >
              <b v-if="needLogin && !live">{{
                t(
                  "يلزم تسجيل الدخول للوصول إلى الصفحات الداخلية. توقف الفحص قبل تحليل صفحة الدخول.",
                  "Sign-in required. Review paused before analyzing the login screen.",
                )
              }}</b>
              <template v-if="live">
                <b>{{
                  t(
                    "سجّل الدخول بنفسك في النافذة الجديدة وأكمل رمز التحقق إن طُلب.",
                    "Sign in directly in the new window and complete any verification.",
                  )
                }}</b>
                <code>{{ openedTarget }}</code>
                <p>
                  {{
                    t(
                      "افتح الصفحة المطلوبة في التبويب نفسه ثم تابع هنا. سيُفحص العرض العادي وعرض 390 بكسل. يمكنك إضافة صفحات أخرى خلال 10 دقائق. لا تُرسل كلمة المرور أو الرمز. راجع العناوين واحذف أي بيانات شخصية قبل التحليل.",
                      "Open the page in the same tab, then continue here. Samples desktop and 390px layouts. Add other views within 10 minutes. Never share credentials. Remove personal data from labels before analysis.",
                    )
                  }}
                </p>
                <button
                  class="primary"
                  :disabled="busy || preview?.docs.length >= 16"
                  @click="guidedAction('capture')"
                >
                  {{
                    preview
                      ? t("إضافة الصفحة الحالية", "Add current page")
                      : t("متابعة الفحص بعد الدخول", "Continue after login")
                  }}
                </button>
                <button :disabled="busy" @click="guidedAction('close')">
                  {{ t("إغلاق جلسة المتصفح", "Close browser session") }}
                </button>
              </template>
              <template v-else-if="db.guided">
                <p>
                  {{
                    t(
                      "للمواقع التي تتطلب الدخول أو تستخدم JavaScript، افتح جلسة محلية مؤقتة لموقع موثوق ومصرّح لك بمراجعته.",
                      "For sign-in or JavaScript pages, open a temporary local session only for a trusted site you may review.",
                    )
                  }}
                </p>
                <button
                  :disabled="busy || !target.trim()"
                  @click="guidedAction('open')"
                >
                  {{
                    t("فتح المتصفح لتسجيل الدخول", "Open browser to sign in")
                  }}
                </button>
              </template>
              <template v-else-if="needLogin"
                ><p>
                  {{
                    t(
                      "شغّل وضع المتصفح المحلي من PowerShell ثم أعد المحاولة.",
                      "Start local browser mode in PowerShell and retry.",
                    )
                  }}
                </p>
                <code
                  >powershell.exe -NoProfile -File .\start-guided.ps1</code
                ></template
              >
            </section>
            <template v-if="!preview && !live">
              <button v-if="pending" @click="restore">
                {{ t("العودة للعينة السابقة", "Back to previous sample") }}
              </button>
              <input
                v-if="kind !== 'web'"
                v-model="portion"
                maxlength="120"
                :placeholder="
                  t(
                    'اختياري · جزء من مسار الملفات مثل checkout',
                    'Optional · filter file paths, e.g. checkout',
                  )
                "
              />
              <input
                v-if="kind !== 'project'"
                dir="ltr"
                type="url"
                v-model="target"
                @input="needLogin = false"
                :placeholder="
                  kind === 'web'
                    ? 'https://example.com/checkout'
                    : 'https://github.com/owner/project'
                "
              />
              <div v-else class="stack">
                <input
                  type="file"
                  multiple
                  @change="files = Array.from($event.target.files)"
                /><small
                  >ZIP · CSV · XLSX ·
                  {{ t("ملفات نصية أو برمجية", "Text or source files") }} · 10
                  MB</small
                >
              </div>
              <p>
                {{
                  t(
                    "صفحة HTML عامة واحدة دون تشغيل JavaScript، أو عينة من الفرع الافتراضي أو الملفات. حتى 16 ملفًا و60 ألف حرف. لا ترفع أسرارًا أو بيانات شخصية.",
                    "One public HTML response without JS execution, or a sample of the default branch or files. Up to 16 files and 60,000 characters. Remove secrets and personal data.",
                  )
                }}
              </p>
              <button
                class="primary"
                :disabled="busy || (!target && !files.length)"
                @click="read"
              >
                {{ t("معاينة المحتوى", "Preview material") }}
              </button></template
            >
            <template v-else-if="preview">
              <div class="row">
                <b
                  >{{ preview.docs.length }} / {{ preview.eligible }}
                  {{ t("مصادر مؤهلة", "eligible sources") }}</b
                ><button @click="source(kind)">
                  {{ t("تغيير المصدر", "Change source") }}
                </button>
              </div>
              <button @click="bundle">
                <Plus />{{
                  t(
                    "قارن مع مصدر إضافي في الفحص نفسه",
                    "Pair with another source in this review",
                  )
                }}
              </button>
              <small :class="{ red: chars > 60000 || preview.docs.length > 16 }"
                >{{ chars }} / 60000 · {{ preview.docs.length }} / 16
                {{
                  t(
                    "ملفًا. اختصر أو استبعد النصوص الزائدة قبل التحليل.",
                    "files. Trim or remove excess material before review.",
                  )
                }}</small
              >
              <input
                v-model="label"
                dir="auto"
                maxlength="200"
                :placeholder="t('اسم الفحص', 'Scan label')"
              />
              <details v-for="(d, n) in preview.docs" :key="d.path + n">
                <summary>
                  {{ d.path }} · {{ d.text.length }}
                  {{ d.partial ? t("جزئي", "partial") : "" }}
                </summary>
                <textarea dir="auto" v-model="d.text"></textarea
                ><button @click="preview.docs.splice(n, 1)">
                  {{ t("استبعاد الملف", "Exclude file") }}
                </button>
              </details>
              <textarea
                maxlength="1500"
                v-model="goal"
                :placeholder="
                  t(
                    'اشرح السلوك المتوقع، مثل منع تكرار دفع الفاتورة',
                    'Describe expected behavior, e.g. invoices must be paid once',
                  )
                "
              ></textarea>
              <label
                ><input type="checkbox" v-model="consent" />
                {{
                  t(
                    "راجعت النصوص ولدي إذن بإرسالها مع السياق إلى OpenAI في ثلاث مراحل مدفوعة حسب الاستخدام. تُحفظ الأدلة للفريق.",
                    "I reviewed this material and may send it and context to OpenAI in three metered passes. Evidence is saved for the team.",
                  )
                }}</label
              >
              <p v-if="!db.ai">{{t("المعاينة فقط. أعد تشغيل السكربت مع ‎-EnableAI وأدخل المفتاح في PowerShell قبل الفحص.", "Preview only. Restart the script with -EnableAI and enter the key in PowerShell.")}}</p>
              <p v-else-if="!consent">{{t("راجع العينة وأكّد الإذن أعلاه لتفعيل التحليل.", "Review the sample and confirm permission above to enable analysis.")}}</p>
              <button
                class="primary"
                :disabled="
                  busy ||
                  chars > 60000 ||
                  !chars ||
                  preview.docs.length > 16 ||
                  !db.ai ||
                  !consent ||
                  !preview.docs.length ||
                  !label.trim()
                "
                @click="scan"
              >
                <Sparkles />{{ t("ابدأ التحليل الذكي", "Start AI review") }}
              </button>
            </template>
          </section></template
        >
        <template v-else-if="page === 11"
          ><section class="stack">
            <h2>{{ db.org }}</h2>
            <div class="row" v-for="m in db.members">
              {{ m.name }} <b>{{ l(m.role) }}</b>
            </div>
            <div class="row" v-if="db.role === 'admin'">
              <select v-model="role">
                <option v-for="r in ['viewer', 'editor']" :value="r">
                  {{ l(r) }}
                </option></select
              ><button @click="inviteUser">
                {{ t("إنشاء رمز دعوة ليوم واحد", "Create one-day invitation") }}
              </button>
            </div>
            <code v-if="invite">{{ invite }}</code>
          </section>
          <section class="stack">
            <h2>{{ t("التحقق بخطوتين", "Two-factor authentication") }}</h2>
            <b v-if="db.otp">✓ {{ t("مفعّل", "Enabled") }}</b
            ><template v-else
              ><template v-if="secret"
                >{{
                  t(
                    "أدخل المفتاح في تطبيق المصادقة",
                    "Enter this key in an authenticator",
                  )
                }}<code>{{ secret }}</code
                ><input v-model="otp" placeholder="OTP" /></template
              ><button @click="enable">
                {{ secret ? t("تحقق", "Confirm") : t("إعداد", "Set up") }}
              </button></template
            >
          </section></template
        >
        <section v-else-if="page === 12 || page === 13" class="stack">
          <input
            v-if="page === 13"
            type="search"
            v-model="filter"
            :placeholder="
              t('ابحث في نتائج جميع الفحوصات', 'Search all reviews')
            "
          />
          <p v-else>
            {{
              t(
                "المشكلات العالية أو المتأخرة أو المسندة إليك عبر جميع الفحوصات",
                "Open high-priority, overdue or assigned to you across all reviews",
              )
            }}
          </p>
          <b
            >{{ (page === 12 ? alerts : matches).length }}
            {{ t("نتيجة", "results") }}</b
          >
          <button
            class="row"
            v-for="i in page === 12 ? alerts : matches"
            @click="
              selectJob(i.job);
              show(i);
            "
          >
            #{{ i.job }} · XR-{{ i.id }} · {{ i.title }}
            <small>{{ i.owner }} · {{ l(i.state) }} · {{ i.due }}</small>
          </button>
        </section>
        <template v-else-if="page === 7"
          ><section>
            <div class="event" v-for="e in db.events">
              <Clock />
              <div>
                <b
                  >{{ l(e.action) }} {{ e.job ? "#" + e.job : "" }}
                  {{ e.issue ? "XR-" + e.issue : "" }}</b
                >
                <p>{{ e.note }}</p>
                <small>{{ e.actor }} · {{ when(e.created) }}</small>
              </div>
            </div>
            <p v-if="!db.events.length">
              {{ t("لا نشاط بعد", "No activity yet") }}
            </p>
          </section></template
        >
        <template v-else>
          <section v-if="!current" class="hero">
            <ScanLine />
            <h2>{{ t("ابدأ من المصدر", "Start from the source") }}</h2>
            <p>
              {{
                t(
                  "ستظهر مؤشرات المتابعة بعد أول تحليل. اختر رابطًا أو مشروعًا لمراجعة محتواه.",
                  "Tracking starts with your first review. Choose a URL or project to inspect.",
                )
              }}
            </p>
            <button v-if="!readonly" @click="go(1)">
              {{ t("اختيار المصدر", "Choose source") }} <ChevronRight />
            </button>
          </section>
          <template v-else>
            <div class="row meta">
              <b>#{{ job }} · {{ current.label }}</b
              ><small
                >{{ l(current.kind) }} · {{ when(current.created) }} ·
                {{ current.model }}</small
              >
            </div>
            <details>
              <summary>
                {{ t("نطاق العينة", "Sample coverage") }} ·
                {{ coverage.files.length }} / {{ coverage.eligible }} ·
                {{ coverage.chars }} {{ t("حرف", "characters") }}
                {{ coverage.partial ? t("· جزئي", "· partial") : "" }}
              </summary>
              <code>{{ coverage.ref }} {{ coverage.files.join(" · ") }}</code>
            </details>
            <section v-if="current.status !== 'done'">
              <h2>{{ l(current.status) }}</h2>
              <template v-if="current.status === 'running'"
                ><progress max="3" :value="current.stage"></progress>
                {{ current.stage }} / 3 ·
                {{
                  [
                    null,
                    t("تجربة العميل", "User journeys"),
                    t("قواعد العمل", "Business rules"),
                    t("مراجعة الأدلة", "Evidence review"),
                  ][current.stage]
                }}</template
              >
              <p v-else>{{ failure }}</p>
            </section>
            <template v-else>
              <div v-if="[0, 10].includes(page)" class="metrics">
                <button
                  v-for="([icon, k, v], n) in metrics"
                  @click="
                    go(2);
                    if (n === 1) {
                      sev = 'high';
                      highOpen = true;
                    }
                    onlyLate = n === 2;
                    if (n === 3) status = 'verified';
                  "
                >
                  <component :is="icon" /><span>{{ k }}</span
                  ><strong>{{ v }}</strong>
                </button>
              </div>
              <p v-if="!issues.length">
                {{
                  t(
                    "لم تتأكد نتائج ضمن العينة. قد توجد مشكلات خارجها.",
                    "No supported findings in this sample. Other issues may exist.",
                  )
                }}
              </p>
              <template v-else>
                <section class="hero" v-if="page === 0">
                  <div class="row">
                    <h2>{{ t("تقدم التحقق", "Verification progress") }}</h2>
                    <strong
                      >{{
                        Math.round((verified / issues.length) * 100)
                      }}%</strong
                    >
                  </div>
                  <progress :max="issues.length" :value="verified"></progress>
                  <div class="row">
                    <span v-for="s in states"
                      >{{ l(s) }} ·
                      {{ issues.filter((i) => i.state === s).length }}</span
                    >
                  </div>
                </section>
                <section v-if="page === 9" class="stack">
                  <Sparkles />
                  <h2>
                    {{ t("اسأل عن أدلة هذا الفحص", "Ask about this review") }}
                  </h2>
                  <button
                    @click="
                      question = t(
                        'رتّب أول ثلاث خطوات حسب الأثر واذكر الأدلة',
                        'Prioritize three actions by impact with evidence',
                      )
                    "
                  >
                    {{
                      t("ما الذي أصلحه أولاً؟", "What should I fix first?")
                    }}</button><textarea v-model="question"></textarea
                  ><button
                    :disabled="!question || readonly || !db.ai || busy"
                    class="primary"
                    @click="ask"
                  >
                    {{
                      t(
                        "إرسال السؤال والنتائج إلى OpenAI",
                        "Send question and findings to OpenAI",
                      )
                    }}
                  </button>
                  <p class="answer">{{ answer }}</p>
                </section>
                <template v-else-if="page === 10"
                  ><section class="row">
                    <a :href="'/api/report/' + job">Excel ↓</a
                    ><button @click="print">
                      {{ t("طباعة / PDF", "Print / PDF") }}</button
                    ><select v-model="compare">
                      <option :value="0">
                        {{ t("مقارنة بفحص آخر", "Compare another scan") }}
                      </option>
                      <option
                        v-for="j in db.jobs.filter(
                          (j) => j.status === 'done' && j.id !== job,
                        )"
                        :value="j.id"
                      >
                        #{{ j.id }} {{ j.label }}
                      </option></select
                    ><span v-if="compare"
                      >{{ t("فرق عدد النتائج", "Finding count change") }}
                      {{
                        issues.length -
                        db.issues.filter((i) => i.job === compare).length
                      }}</span
                    >
                  </section>
                  <section v-if="compare">
                    <b>{{
                      t(
                        "أدلة لم تتكرر في الفحص المحدد. هذا لا يُثبت الإصلاح.",
                        "Evidence absent from current review. This does not confirm a fix.",
                      )
                    }}</b>
                    <p v-for="i in prior.filter((i) => !repeated(i, issues))">
                      XR-{{ i.id }} · {{ i.title }}
                    </p>
                  </section>
                  <section v-for="i in issues">
                    <small v-if="compare">{{
                      repeated(i, prior)
                        ? t("الدليل متكرر", "Recurring evidence")
                        : t("دليل مختلف", "Different evidence")
                    }}</small>
                    <h3>XR-{{ i.id }} · {{ i.title }}</h3>
                    {{ l(i.severity) }} · {{ l(i.state) }} · {{ i.owner }}
                    {{ i.due
                    }}<code>{{ i.path }}:{{ i.line }} — {{ i.quote }}</code>
                    <p>{{ i.cause }} · {{ i.impact }}</p>
                    <b>{{ i.fix }}</b>
                    <p>{{ i.test }}</p>
                  </section></template
                >
                <div
                  v-else-if="page === 6"
                  v-for="i in issues"
                  class="map"
                  @click="show(i)"
                >
                  <section>
                    <b>XR-{{ i.id }}</b>
                    <p>{{ i.cause }}</p>
                  </section>
                  <ChevronRight />
                  <section>{{ i.title }}</section>
                  <ChevronRight />
                  <section>{{ i.impact }}</section>
                </div>
                <section v-else class="stack">
                  <div class="row">
                    <h2>{{ t("النتائج", "Findings") }} · {{ list.length }}</h2>
                    <button v-if="page === 0" @click="go(2)">
                      {{ t("عرض الكل", "View all") }} <ArrowUpRight />
                    </button>
                  </div>
                  <div class="row" v-if="page !== 0">
                    <input
                      type="search"
                      v-model="filter"
                      :placeholder="
                        t(
                          'بحث بالاسم أو الدليل أو المسؤول',
                          'Search title, evidence or owner',
                        )
                      "
                    /><select v-model="sev" @change="highOpen = false">
                      <option value="">
                        {{ t("كل الأولويات", "All priorities") }}
                      </option>
                      <option v-for="s in ['high', 'medium', 'low']" :value="s">
                        {{ l(s) }}
                      </option></select
                    ><select v-model="status" @change="highOpen = false">
                      <option value="">
                        {{ t("كل الحالات", "All states") }}
                      </option>
                      <option v-for="s in states" :value="s">
                        {{ l(s) }}
                      </option></select
                    ><label
                      ><input type="checkbox" v-model="onlyLate" />{{
                        t("متأخرة", "Overdue")
                      }}</label
                    >
                  </div>
                  <button
                    class="item"
                    v-for="i in list.slice(0, page === 0 ? 5 : undefined)"
                    @click="show(i)"
                  >
                    <span :class="['chip', i.severity]">{{
                      l(i.severity)
                    }}</span>
                    <div>
                      <b>{{ i.title }}</b><small
                        >XR-{{ i.id }} · {{ l(i.category) }} · {{ i.path }}:{{
                          i.line
                        }}
                        · {{ i.confidence }}%</small
                      >
                      <p v-if="page === 8">{{ i.fix }} · {{ i.test }}</p>
                    </div>
                    <span
                      >{{ i.owner || "—" }}
                      <small :class="{ red: late(i) }">{{ i.due }}</small></span
                    ><span>{{ l(i.state) }}</span
                    ><ArrowUpRight />
                  </button>
                  <p v-if="!list.length">
                    {{ t("لا توجد نتائج مطابقة", "No matching results") }}
                  </p>
                </section>
              </template></template
            ></template
          >
          <section v-if="page === 0 && current">
            <h2>{{ t("الفحوصات الأخيرة", "Recent scans") }}</h2>
            <button
              class="row history"
              v-for="j in db.jobs.slice(0, 6)"
              @click="selectJob(j.id)"
            >
              #{{ j.id }} · {{ j.label }}
              <small>{{ l(j.status) }} · {{ when(j.created) }}</small>
            </button>
          </section>
        </template>
      </div>
    </main>
    <div class="shade" v-if="detail" @click.self="detail = null">
      <article class="stack">
        <div class="row">
          <b>XR-{{ detail.id }} · {{ l(detail.severity) }}</b
          ><button @click="detail = null"><X /></button>
        </div>
        <h2>{{ detail.title }}</h2>
        <small
          >{{ t("ثقة النموذج", "Model confidence") }} {{ detail.confidence }}% ·
          {{ t("سطر في العينة", "Snapshot line") }} {{ detail.line }}</small
        ><code dir="auto">{{ detail.path }}<br />{{ detail.quote }}</code>
        <template v-for="(k, n) in ['cause', 'impact', 'fix', 'test']"
          ><b>{{
            t(
              ...[
                ["السبب المحتمل", "Likely cause"],
                ["الأثر المحتمل", "Possible impact"],
                ["الإجراء", "Action"],
                ["اختبار التحقق", "Verification test"],
              ][n],
            )
          }}</b
          >{{ detail[k] }}</template
        >
        <template v-if="!readonly"
          ><select v-model="detail.owner">
            <option value="">{{ t("بدون مسؤول", "Unassigned") }}</option>
            <option v-for="m in db.members.filter((m) => m.role !== 'viewer')">
              {{ m.name }}
            </option></select
          ><input type="date" v-model="detail.due" /><select
            v-model="detail.state"
          >
            <option v-for="s in states" :value="s">{{ l(s) }}</option></select
          ><textarea
            v-model="detail.note"
            :placeholder="
              t(
                'تعليق أو دليل الاختبار. احفظ حالة انتظار التحقق أولاً قبل الإغلاق.',
                'Comment or evidence. Save Testing first, then verify with evidence.',
              )
            "
          ></textarea
          ><button class="primary" @click="save">
            {{ t("حفظ التحديث", "Save update") }}
          </button></template
        >
        <label v-if="!readonly"
          >{{ t("إرفاق دليل للفريق فقط", "Attach team-only evidence") }} · 2
          MB<input type="file" accept=".txt,.png,.pdf,.jpg" @change="attach"
        /></label>
        <a
          v-for="a in db.attachments.filter((a) => a.issue === detail.id)"
          :href="'/api/evidence/' + a.id"
          >{{ a.filename }} ↓</a
        >
        <p v-for="e in db.events.filter((e) => e.issue === detail.id)">
          {{ when(e.created) }} · {{ e.actor }} · {{ l(e.action) }} ·
          {{ e.note }}
        </p>
      </article>
    </div>
  </template>
</template>
