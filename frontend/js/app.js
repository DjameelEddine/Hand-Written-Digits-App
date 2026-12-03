/* Drawing screen. One iteration is the ten digits 0 through 9. */

const INK_PIXELS = 800

/* crypto.randomUUID only exists in secure contexts (HTTPS / localhost).
   On a plain http://LAN-IP origin it is undefined, so build the id from
   getRandomValues, which works everywhere. */
function newId() {
  if (window.crypto && typeof window.crypto.randomUUID === "function") {
    return window.crypto.randomUUID()
  }
  const bytes = new Uint8Array(16)
  window.crypto.getRandomValues(bytes)
  bytes[6] = (bytes[6] & 0x0f) | 0x40
  bytes[8] = (bytes[8] & 0x3f) | 0x80
  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("")
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`
}

function loadContributorId() {
  const key = "digits-contributor-id"
  try {
    const existing = localStorage.getItem(key)
    if (existing) return existing
  } catch (_error) {
    /* storage unavailable; fall through and use an in-memory id */
  }
  const created = newId()
  try {
    localStorage.setItem(key, created)
  } catch (_error) {
    /* storage unavailable; the id just will not persist */
  }
  return created
}

/* Every visible string, per language. Only text changes between languages;
   the flow and the layout stay identical. */
const MESSAGES = {
  en: {
    introEyebrow: "Before you start",
    introTitle: "How this works",
    intro1: "Each iteration asks you to draw every digit from 0 to 9, one at a time.",
    intro2: "Draw on the black pad, then press Next. Press Clear if you want to redo the stroke.",
    intro3: "Each saved digit adds 1 DA, Each user can add up to 100 DA.",
    intro4: "The total amount (5 000 DA) will be sent by the team members to support Gaza.",
    understand: "I understand",
    banner: "The checker model is not loaded. Digits will be saved.",
    sharedGoal: "Shared goal",
    yourContribution: "Your contribution",
    currency: "DA",
    capNote: "Your 100 DA is complete. New digits are still saved.",
    iteration: "Iteration",
    iterationComplete: "Iteration complete",
    doneSummary: "All ten digits were saved.",
    startNext: "Start the next iteration",
    prompt: "Please draw the digit",
    clear: "Clear",
    next: "Next",
    checking: "Saving…",
    hint: "White brush on black. Draw the digit large, inside the pad.",
    errorEmpty: "Draw the digit before continuing.",
    errorSave: "Could not save this digit. Try again.",
    errorServer: "The server is not reachable.",
  },
  fr: {
    introEyebrow: "Avant de commencer",
    introTitle: "Comment ça marche",
    intro1: "À chaque itération, vous dessinez chaque chiffre de 0 à 9, un par un.",
    intro2: "Dessinez sur le fond noir, puis appuyez sur Suivant. Appuyez sur Effacer pour refaire le tracé.",
    intro3: "Chaque chiffre enregistré ajoute 1 DA, Chaque utilisateur peut ajouter jusqu'à 100 DA.",
    intro4: "La somme totale (5 000 DA) sera envoyée par les membres de l'équipe pour soutenir Gaza.",
    understand: "J'ai compris",
    banner: "Le modèle de vérification n'est pas chargé. Les chiffres seront enregistrés.",
    sharedGoal: "Objectif commun",
    yourContribution: "Votre contribution",
    capNote: "Vos 100 DA sont atteints. Les nouveaux chiffres sont quand même enregistrés.",
    iteration: "Itération",
    iterationComplete: "Itération terminée",
    doneSummary: "Les dix chiffres ont été enregistrés.",
    startNext: "Commencer l'itération suivante",
    prompt: "Dessinez le chiffre",
    clear: "Effacer",
    next: "Suivant",
    checking: "Enregistrement…",
    hint: "Pinceau blanc sur noir. Dessinez le chiffre en grand, dans le cadre.",
    errorEmpty: "Dessinez le chiffre avant de continuer.",
    errorSave: "Impossible d'enregistrer ce chiffre. Réessayez.",
    errorServer: "Le serveur est injoignable.",
  },
  ar: {
    introEyebrow: "قبل أن تبدأ",
    introTitle: "كيف يعمل هذا",
    intro1: "في كل جولة، ارسم كل رقم من 0 إلى 9، واحدًا تلو الآخر.",
    intro2: "ارسم على اللوحة السوداء، ثم اضغط «التالي». اضغط «مسح» لإعادة الرسم.",
    intro3: "كل رقم محفوظ يضيف 1 دج. يمكن لكل مستخدم إضافة ما يصل إلى 100 دج.",
    intro4: "سيُرسل المبلغ الإجمالي (5\u00A0000 دج) من طرف أعضاء الفريق لدعم غزة.",
    understand: "فهمت",
    banner: "لم يتم تحميل نموذج التحقق. سيتم حفظ الأرقام.",
    sharedGoal: "الهدف المشترك",
    yourContribution: "مساهمتك",
    currency: "دج",
    capNote: "اكتملت مساهمتك البالغة 100 دج. ما زالت الأرقام الجديدة تُحفظ.",
    iteration: "الجولة",
    iterationComplete: "اكتملت الجولة",
    doneSummary: "تم حفظ الأرقام العشرة.",
    startNext: "ابدأ الجولة التالية",
    prompt: "ارسم الرقم",
    clear: "مسح",
    next: "التالي",
    checking: "جارٍ الحفظ…",
    hint: "فرشاة بيضاء على أسود. ارسم الرقم كبيرًا داخل اللوحة.",
    errorEmpty: "ارسم الرقم قبل المتابعة.",
    errorSave: "تعذّر حفظ هذا الرقم. حاول مجددًا.",
    errorServer: "لا يمكن الوصول إلى الخادم.",
  },
}

const LANGUAGES = [
  { code: "en", label: "English" },
  { code: "fr", label: "Français" },
  { code: "ar", label: "العربية" },
]

const { createApp } = Vue

createApp({
  data() {
    return {
      showIntro: true,
      lang: "en",
      languages: LANGUAGES,
      contributorId: loadContributorId(),
      iteration: 1,
      step: 0,
      iterationDone: false,
      submitting: false,
      status: null,
      justAwarded: false,
      globalDa: 0,
      userDa: 0,
      goal: 5000,
      userCap: 100,
      modelLoaded: true,
      canvas: null,
      ctx: null,
      drawing: false,
      lastPoint: null,
      plusTimer: null,
    }
  },
  computed: {
    t() {
      return MESSAGES[this.lang] || MESSAGES.en
    },
    currentDigit() {
      return this.step
    },
    goalPercent() {
      if (!this.goal) return 0
      return Math.min(100, (this.globalDa / this.goal) * 100)
    },
    userPercent() {
      if (!this.userCap) return 0
      return Math.min(100, (this.userDa / this.userCap) * 100)
    },
  },
  watch: {
    lang: {
      immediate: true,
      handler(code) {
        document.documentElement.lang = code
        document.documentElement.dir = code === "ar" ? "rtl" : "ltr"
      },
    },
    showIntro: {
      immediate: true,
      handler(open) {
        document.body.classList.toggle("modal-open", open)
        if (!open) return
        this.$nextTick(() => {
          const button = document.getElementById("understand")
          if (button) button.focus()
        })
      },
    },
  },
  mounted() {
    window.addEventListener("resize", this.resizeCanvas)
    window.addEventListener("orientationchange", this.resizeCanvas)
    this.prepareCanvas()
    this.refreshProgress()
  },
  methods: {
    formatDa(value) {
      return String(value).replace(/\B(?=(\d{3})+(?!\d))/g, " ")
    },
    setLang(code) {
      this.lang = code
    },
    async refreshProgress() {
      try {
        const response = await fetch("/api/progress", { headers: this.headers() })
        if (!response.ok) return
        this.applyProgress(await response.json())
      } catch (_error) {
        this.status = { kind: "error", text: this.t.errorServer }
      }
    },
    headers() {
      return { "X-Contributor-Id": this.contributorId }
    },
    applyProgress(body) {
      this.globalDa = body.global_da
      this.userDa = body.user_da
      this.goal = body.goal
      this.userCap = body.user_cap
      this.modelLoaded = body.model_loaded
    },
    prepareCanvas() {
      const canvas = this.$refs.pad
      if (!canvas) return
      const created = this.canvas !== canvas
      this.canvas = canvas
      this.ctx = canvas.getContext("2d", { willReadFrequently: true })
      if (created) {
        canvas.addEventListener("touchmove", (event) => {
          if (event.cancelable) event.preventDefault()
        }, { passive: false })
        canvas.addEventListener("contextmenu", (event) => event.preventDefault())
      }
      this.resizeCanvas()
    },
    /* Match the canvas backing store to its on-screen size times the device
       pixel ratio. A fixed backing store looks thick and aliased on a phone
       because it is stretched onto a small, high-density screen. */
    resizeCanvas() {
      const canvas = this.canvas
      if (!canvas) return
      const rect = canvas.getBoundingClientRect()
      const dpr = window.devicePixelRatio || 1
      const size = Math.max(1, Math.round(Math.max(rect.width, rect.height) * dpr))
      if (canvas.width !== size || canvas.height !== size) {
        canvas.width = size
        canvas.height = size
      }
      this.clearCanvas()
    },
    clearCanvas() {
      if (!this.ctx) return
      this.drawing = false
      this.ctx.fillStyle = "#000"
      this.ctx.fillRect(0, 0, this.canvas.width, this.canvas.height)
      this.ctx.strokeStyle = "#fff"
      this.ctx.fillStyle = "#fff"
      this.ctx.lineWidth = Math.max(6, this.canvas.width * 0.045)
      this.ctx.lineCap = "round"
      this.ctx.lineJoin = "round"
    },
    point(event) {
      const rect = this.canvas.getBoundingClientRect()
      return {
        x: (event.clientX - rect.left) * (this.canvas.width / rect.width),
        y: (event.clientY - rect.top) * (this.canvas.height / rect.height),
      }
    },
    startDraw(event) {
      if (event.pointerType === "mouse" && event.button !== 0) return
      this.status = null
      this.canvas.setPointerCapture(event.pointerId)
      this.drawing = true
      this.lastPoint = this.point(event)
      this.ctx.beginPath()
      this.ctx.arc(this.lastPoint.x, this.lastPoint.y, this.ctx.lineWidth / 2, 0, Math.PI * 2)
      this.ctx.fill()
    },
    moveDraw(event) {
      if (!this.drawing || !this.lastPoint) return
      const next = this.point(event)
      this.ctx.beginPath()
      this.ctx.moveTo(this.lastPoint.x, this.lastPoint.y)
      this.ctx.lineTo(next.x, next.y)
      this.ctx.stroke()
      this.lastPoint = next
    },
    endDraw() {
      this.drawing = false
      this.lastPoint = null
    },
    isTooEmpty() {
      const { data } = this.ctx.getImageData(0, 0, this.canvas.width, this.canvas.height)
      const minInk = INK_PIXELS * ((this.canvas.width * this.canvas.height) / (560 * 560))
      let ink = 0
      for (let i = 0; i < data.length; i += 4) {
        if (data[i] > 40) ink += 1
      }
      return ink < minInk
    },
    async submitDigit() {
      if (this.submitting || this.iterationDone) return
      if (this.isTooEmpty()) {
        this.status = { kind: "error", text: this.t.errorEmpty }
        return
      }

      const label = this.step
      this.submitting = true
      try {
        const response = await fetch("/api/digits", {
          method: "POST",
          headers: Object.assign({ "Content-Type": "application/json" }, this.headers()),
          body: JSON.stringify({
            label,
            image: this.canvas.toDataURL("image/png"),
          }),
        })
        let payload = null
        try {
          payload = await response.json()
        } catch (_error) {
          payload = null
        }
        if (!response.ok) {
          this.status = { kind: "error", text: this.t.errorSave }
          return
        }
        /* The checker verdict stays on the server: the drawing is saved and
           flagged there, and nothing about it is shown here. */
        this.status = null
        this.applyProgress(payload)
        this.flashAward(payload.da_awarded === 1)
        this.step += 1
        if (this.step >= 10) {
          this.iterationDone = true
        } else {
          this.clearCanvas()
        }
      } catch (_error) {
        this.status = { kind: "error", text: this.t.errorServer }
      } finally {
        this.submitting = false
      }
    },
    flashAward(awarded) {
      this.justAwarded = awarded
      clearTimeout(this.plusTimer)
      if (!awarded) return
      this.plusTimer = setTimeout(() => {
        this.justAwarded = false
      }, 1100)
    },
    startNextIteration() {
      this.iteration += 1
      this.step = 0
      this.iterationDone = false
      this.status = null
      this.$nextTick(() => this.prepareCanvas())
    },
  },
}).mount("#app")
