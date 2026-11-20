import { useEffect, useRef, useState } from 'react'

/** Появление при скролле. */
function useReveal<T extends HTMLElement>() {
  const ref = useRef<T | null>(null)
  useEffect(() => {
    const node = ref.current
    if (!node) return
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-in')
            observer.unobserve(entry.target)
          }
        })
      },
      { threshold: 0.18, rootMargin: '0px 0px -8% 0px' },
    )
    observer.observe(node)
    return () => observer.disconnect()
  }, [])
  return ref
}

/** Счётчик, который оживает при появлении. */
function Counter({ to, suffix = '', duration = 1400 }: { to: number; suffix?: string; duration?: number }) {
  const ref = useRef<HTMLSpanElement | null>(null)
  const [value, setValue] = useState(0)

  useEffect(() => {
    const node = ref.current
    if (!node) return
    let frame = 0
    const observer = new IntersectionObserver((entries) => {
      if (!entries[0].isIntersecting) return
      observer.disconnect()
      const start = performance.now()
      const tick = (now: number) => {
        const t = Math.min(1, (now - start) / duration)
        const eased = 1 - Math.pow(1 - t, 3)
        setValue(Math.round(to * eased))
        if (t < 1) frame = requestAnimationFrame(tick)
      }
      frame = requestAnimationFrame(tick)
    }, { threshold: 0.4 })
    observer.observe(node)
    return () => { observer.disconnect(); cancelAnimationFrame(frame) }
  }, [to, duration])

  return <span ref={ref}>{value}{suffix}</span>
}

const MARQUEE = ['КПП', 'ДОКИ', 'ОЧЕРЕДЬ', 'ПОГРУЗКА', 'СМЕНА', '3D-КАРТИНА', 'СОБЫТИЯ', 'KPI']

const STEPS = [
  { n: '01', title: 'Машина на КПП', text: 'Прибытие и груз фиксируются сами. Диспетчер не звонит охране.' },
  { n: '02', title: 'Ожидание видно', text: 'Очередь растёт на глазах, порог превышен — приходит оповещение.' },
  { n: '03', title: 'Назначение дока', text: 'Три группы ворот: свободные подходящие, занятые, неподходящие с причиной.' },
  { n: '04', title: 'Цикл закрыт', text: 'Погрузка, отъезд, выезд. Док освобождён, метрики пересчитаны.' },
]

const THEME_KEY = 'waretwin-landing-theme'

export function Landing() {
  const [menu, setMenu] = useState(false)
  const [theme, setTheme] = useState<'light' | 'dark'>(
    () => (window.localStorage.getItem(THEME_KEY) as 'light' | 'dark') ?? 'light',
  )
  const [progress, setProgress] = useState(0)
  const [activeStep, setActiveStep] = useState(0)
  const stickyRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    window.localStorage.setItem(THEME_KEY, theme)
  }, [theme])

  useEffect(() => {
    const onScroll = () => {
      const y = window.scrollY
      setProgress(Math.min(1, y / 900))

      const node = stickyRef.current
      if (node) {
        const rect = node.getBoundingClientRect()
        const total = rect.height - window.innerHeight
        const passed = Math.min(1, Math.max(0, -rect.top / Math.max(total, 1)))
        setActiveStep(Math.min(STEPS.length - 1, Math.floor(passed * STEPS.length)))
      }
    }
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  const heroRef = useReveal<HTMLDivElement>()
  const statsRef = useReveal<HTMLDivElement>()
  const photosRef = useReveal<HTMLDivElement>()
  const rolesRef = useReveal<HTMLDivElement>()

  return (
    <div className="ld" data-theme={theme}>
      <header className={`ld-nav ${progress > 0.02 ? 'solid' : ''}`}>
        <a className="ld-brand" href="/">
          <span className="ld-mark">W</span>
          <span>WareTwin</span>
        </a>
        <nav className={`ld-links ${menu ? 'open' : ''}`}>
          <a href="#problem">Задача</a>
          <a href="#scene">3D</a>
          <a href="#object">Объект</a>
          <a href="#roles">Доступ</a>
        </nav>
        <div className="ld-nav-actions">
          <button
            type="button"
            className="ld-theme"
            onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')}
            aria-label={theme === 'light' ? 'Включить тёмную тему' : 'Включить светлую тему'}
            title={theme === 'light' ? 'Тёмная тема' : 'Светлая тема'}
          >
            {theme === 'light' ? (
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
                <path d="M21 12.8A9 9 0 1111.2 3a7 7 0 009.8 9.8z" />
              </svg>
            ) : (
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
                <circle cx="12" cy="12" r="4.2" />
                <path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.4 1.4M17.6 17.6L19 19M19 5l-1.4 1.4M6.4 17.6L5 19" />
              </svg>
            )}
          </button>
          <a className="ld-ghost" href="/login">Войти</a>
          <a className="ld-cta" href="/login">Открыть демо</a>
        </div>
        <button type="button" className="ld-burger" aria-label="Меню" onClick={() => setMenu((v) => !v)}>
          <span /><span />
        </button>
      </header>

      <main>
        <section className="ld-hero">
          <div className="ld-hero-glow" style={{ opacity: Math.max(0.12, 0.55 - progress * 0.4) }} />
          <div className="ld-hero-inner">
            <div ref={heroRef} className="ld-hero-copy ld-reveal">
              <div className="ld-eyebrow">Цифровой двойник склада · Кыргызстан</div>
              <h1>
                Склад,<br />
                который <em>видно</em>
              </h1>
              <p className="ld-lead">
                Очередь на КПП, занятость ворот, погрузка и выезд — в одной живой
                картине. Проблема видна до того, как стала простоем.
              </p>
              <div className="ld-hero-actions">
                <a className="ld-cta ld-cta-big" href="/login">Войти в демо</a>
                <a className="ld-link" href="#scene">Как это выглядит <span>↓</span></a>
              </div>
            </div>

            <div
              className="ld-hero-visual"
              style={{ transform: `translateY(${progress * -34}px) scale(${1 - progress * 0.02})` }}
            >
              <div className="ld-shot">
                <img src="/hero.png" alt="Экран платформы WareTwin" />
                <span className="ld-shot-tag">SL-01 · live</span>
              </div>
              <div className="ld-chip ld-chip-a">
                <span className="ld-chip-num">6</span>
                <span>ворот на площадке</span>
              </div>
              <div className="ld-chip ld-chip-b">
                <span className="ld-dot" /> очередь: 1 машина
              </div>
            </div>
          </div>

          <div className="ld-marquee" aria-hidden="true">
            <div className="ld-marquee-track">
              {[...MARQUEE, ...MARQUEE, ...MARQUEE].map((word, i) => (
                <span key={i}>{word}<i>·</i></span>
              ))}
            </div>
          </div>
        </section>

        <section className="ld-problem" id="problem">
          <div className="ld-wrap">
            <div ref={statsRef} className="ld-problem-grid ld-reveal">
              <div className="ld-problem-copy">
                <div className="ld-eyebrow">Задача</div>
                <h2>Между площадкой и системой — разрыв, который стоит денег</h2>
                <p>
                  В учётной системе есть статус «отгрузка в работе». В ней нет
                  ответа на вопрос, что реально происходит у третьего дока прямо
                  сейчас. Диспетчер обзванивает смену или идёт смотреть ногами.
                </p>
              </div>
              <div className="ld-nums">
                <div className="ld-num">
                  <b><Counter to={40} suffix=" мин" /></b>
                  <span>на реакцию, пока площадки не видно</span>
                </div>
                <div className="ld-num">
                  <b><Counter to={3} suffix=" мин" /></b>
                  <span>когда есть очередь, статусы и оповещение</span>
                </div>
                <div className="ld-num">
                  <b><Counter to={0} /></b>
                  <span>ручных отметок: события приходят из системы</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section className="ld-sticky" id="scene" ref={stickyRef}>
          <div className="ld-sticky-inner">
            <div className="ld-sticky-visual">
              <img src="/photos/scene-iso.jpg" alt="Изометрическая 3D-сцена площадки" />
              <div className="ld-sticky-badge">3D · синхронно с событиями</div>
            </div>
            <div className="ld-sticky-copy">
              <div className="ld-eyebrow">Как это работает</div>
              <h2>Один экран вместо восьми окон с камер</h2>
              <ol className="ld-steps">
                {STEPS.map((step, index) => (
                  <li key={step.n} className={index === activeStep ? 'active' : ''}>
                    <span className="ld-step-n">{step.n}</span>
                    <div>
                      <b>{step.title}</b>
                      <p>{step.text}</p>
                    </div>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </section>

        <section className="ld-object" id="object">
          <div className="ld-wrap">
            <div ref={photosRef} className="ld-object-head ld-reveal">
              <div className="ld-eyebrow">Объект</div>
              <h2>Модель собрана с реальной площадки</h2>
              <p>
                Шесть ворот с док-шелтерами, паллетные стеллажи, двор и зона
                ожидания. Это не абстрактная схема — узнаваемое место.
              </p>
            </div>
            <div className="ld-photos">
              <figure className="ld-photo">
                <img src="/photos/facade.jpg" alt="Фасад склада с шестью воротами" loading="lazy" />
                <figcaption>
                  <b>Фасад</b>
                  <span>шесть ворот — столько же доков в модели</span>
                </figcaption>
              </figure>
              <figure className="ld-photo">
                <img src="/photos/racking.jpg" alt="Стеллажи склада внутри" loading="lazy" />
                <figcaption>
                  <b>Внутри</b>
                  <span>паллетное хранение, оранжевые балки</span>
                </figcaption>
              </figure>
            </div>
          </div>
        </section>

        <section className="ld-roles" id="roles">
          <div className="ld-wrap">
            <div ref={rolesRef} className="ld-roles-grid ld-reveal">
              <div className="ld-roles-copy">
                <div className="ld-eyebrow">Доступ</div>
                <h2>Три роли. Разные права.</h2>
                <p>Роль проверяется на сервере, а не только прячется в интерфейсе.</p>
                <a className="ld-cta" href="/login">Войти в демо</a>
              </div>
              <div className="ld-role-cards">
                <article>
                  <span>01</span>
                  <h3>Диспетчер</h3>
                  <p>Очередь, назначение доков, подтверждение приёмки.</p>
                </article>
                <article>
                  <span>02</span>
                  <h3>Администратор</h3>
                  <p>Пользователи, роли, демонстрационный сценарий.</p>
                </article>
                <article>
                  <span>03</span>
                  <h3>Наблюдатель</h3>
                  <p>Смотрит площадку и журнал без права менять.</p>
                </article>
              </div>
            </div>
          </div>
        </section>

        <section className="ld-final">
          <div className="ld-final-glow" />
          <div className="ld-wrap ld-final-inner">
            <div className="ld-eyebrow">Учебный стенд · данные синтетические</div>
            <h2>Посмотрите, как это работает<br />на живой сцене</h2>
            <p>
              Демо открывается в браузере: очередь, назначение дока, погрузка и
              выезд — за пару минут.
            </p>
            <div className="ld-hero-actions">
              <a className="ld-cta ld-cta-big" href="/login">Открыть демо</a>
              <a className="ld-link" href="/login">Демо-доступы <span>→</span></a>
            </div>
          </div>
        </section>
      </main>

      <footer className="ld-footer">
        <div className="ld-wrap ld-footer-inner">
          <a className="ld-brand" href="/">
            <span className="ld-mark">W</span>
            <span>WareTwin</span>
          </a>
          <p>Цифровой двойник склада · учебный проект</p>
          <nav>
            <a href="/login">Вход</a>
            <a href="#object">Объект</a>
            <a href="#roles">Доступ</a>
          </nav>
        </div>
      </footer>
    </div>
  )
}
