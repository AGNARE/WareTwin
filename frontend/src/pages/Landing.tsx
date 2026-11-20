import { useState } from 'react'

const FEATURES = [
  {
    title: 'Площадка целиком',
    text: 'Изометрическая 3D-сцена: корпус, шесть ворот, двор, машины и погрузчики. Всё, что происходит, видно в одном окне, а не в восьми.',
    metric: '9 экранов',
  },
  {
    title: 'Очередь и доки',
    text: 'Машина на КПП, время ожидания, свободные и занятые ворота. Назначение — кнопкой, с проверкой на сервере: занятый или неподходящий док не пройдёт.',
    metric: '6 ворот',
  },
  {
    title: 'Машинное зрение',
    text: 'Камера сама находит объекты в зоне дока и превращает их в события. Детекция подтверждается тремя кадрами, чтобы лента не шумела.',
    metric: 'mAP 0.861',
  },
]

const STEPS = [
  ['01', 'Машина на КПП', 'Фиксируется прибытие и груз: обычный или холодовой.'],
  ['02', 'Ожидание', 'Если подходящий док занят — машина в очереди, время растёт, приходит оповещение.'],
  ['03', 'Назначение', 'Диспетчер видит три группы ворот и выбирает свободный подходящий.'],
  ['04', 'Погрузка и выезд', 'Цикл закрывается событиями, док освобождается, метрики пересчитываются.'],
]

const ROLES = [
  ['Диспетчер', 'Ведёт смену: очередь, назначение доков, подтверждение приёмки.'],
  ['Администратор', 'Управляет пользователями, ролями и демонстрационным сценарием.'],
  ['Наблюдатель', 'Смотрит площадку и журнал без права менять состояние.'],
]

export function Landing() {
  const [menu, setMenu] = useState(false)

  return (
    <div className="lp">
      <header className="lp-nav">
        <a className="lp-brand" href="/">
          <span className="brand-mark">W</span>
          <span>WareTwin</span>
        </a>
        <nav className={`lp-links ${menu ? 'open' : ''}`}>
          <a href="#product">Возможности</a>
          <a href="#how">Как работает</a>
          <a href="#roles">Роли</a>
          <a href="#limits">Ограничения</a>
        </nav>
        <div className="lp-nav-actions">
          <a className="lp-ghost" href="/login">Войти</a>
          <a className="lp-cta" href="/login">Открыть демо</a>
        </div>
        <button
          type="button"
          className="lp-burger"
          aria-label="Меню"
          onClick={() => setMenu((v) => !v)}
        >
          <span /><span /><span />
        </button>
      </header>

      <section className="lp-hero">
        <div className="lp-hero-text">
          <div className="lp-kicker">Цифровой двойник склада</div>
          <h1>Склад, который<br />видно целиком</h1>
          <p className="lp-lead">
            Очередь на КПП, занятость ворот, погрузка и выезд — в одной живой
            картине. Диспетчер видит проблему до того, как она стала простоем.
          </p>
          <div className="lp-actions">
            <a className="lp-cta" href="/login">Войти в демо</a>
            <a className="lp-ghost" href="#product">Что внутри</a>
          </div>
          <dl className="lp-facts">
            <div><dt>3</dt><dd>площадки</dd></div>
            <div><dt>6</dt><dd>ворот на площадке</dd></div>
            <div><dt>29</dt><dd>автотестов</dd></div>
          </dl>
        </div>

        <figure className="lp-hero-media">
          <img src="/hero.png" alt="Экран платформы: 3D-площадка, очередь и панели" />
          <figcaption>
            Демонстрационная площадка SL-01 · данные синтетические
          </figcaption>
        </figure>
      </section>

      <section className="lp-strip">
        <div className="lp-strip-item">
          <b>15–40 мин</b>
          <span>типичная реакция на проблему, когда площадку не видно</span>
        </div>
        <div className="lp-strip-item">
          <b>до 2–3 мин</b>
          <span>когда есть очередь, статусы доков и оповещение по правилу</span>
        </div>
        <div className="lp-strip-item">
          <b>0</b>
          <span>ручных отметок: события приходят из системы, а не из памяти смены</span>
        </div>
      </section>

      <section className="lp-photos">
        <figure>
          <img src="/photos/facade.jpg" alt="Фасад склада: шесть ворот с док-шелтерами" loading="lazy" />
          <figcaption>Фасад: шесть ворот с док-шелтерами — столько же доков в модели</figcaption>
        </figure>
        <figure>
          <img src="/photos/racking.jpg" alt="Внутри склада: паллетные стеллажи" loading="lazy" />
          <figcaption>Внутри: паллетные стеллажи, оранжевые балки — та же геометрия в 3D</figcaption>
        </figure>
      </section>

      <section className="lp-3d">
        <figure>
          <img src="/photos/scene-iso.jpg" alt="Изометрическая 3D-сцена площадки" loading="lazy" />
        </figure>
        <div>
          <div className="lp-kicker">3D-модель площадки</div>
          <h2>Не схема, а место, которое узнают</h2>
          <p>
            Площадка собрана в масштабе: корпус, шесть ворот, двор, КПП, зона
            ожидания. Машина, которая стоит у дока, стоит там же, где и в жизни —
            и это видно без объяснений.
          </p>
          <ul>
            <li>состояние приходит из симулятора, а не рисуется картинкой</li>
            <li>нажимаете на машину — видите рейс и время ожидания</li>
            <li>сцена меняется синхронно с журналом событий</li>
          </ul>
        </div>
      </section>
      <section className="lp-section" id="product">
        <div className="lp-section-head">
          <div className="lp-kicker">Возможности</div>
          <h2>Три вещи, которых нет в учётной системе</h2>
        </div>
        <div className="lp-features">
          {FEATURES.map((f) => (
            <article key={f.title} className="lp-feature">
              <div className="lp-feature-metric">{f.metric}</div>
              <h3>{f.title}</h3>
              <p>{f.text}</p>
            </article>
          ))}
        </div>

        <div className="lp-shots">
          <figure>
            <img src="/screen-docks.png" alt="Карточка машины и выбор дока" />
            <figcaption>Выбор дока: подходят и свободны, заняты, не подходят — с причиной</figcaption>
          </figure>
          <figure>
            <img src="/screen-analytics.png" alt="Аналитика KPI" />
            <figcaption>Метрики из событий: ожидание, время у дока, время на территории</figcaption>
          </figure>
        </div>
      </section>

      <section className="lp-section lp-how" id="how">
        <div className="lp-section-head">
          <div className="lp-kicker">Как работает</div>
          <h2>От КПП до выезда — четыре шага</h2>
        </div>
        <ol className="lp-steps">
          {STEPS.map(([num, title, text]) => (
            <li key={num}>
              <span className="lp-step-num">{num}</span>
              <div>
                <h3>{title}</h3>
                <p>{text}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className="lp-section" id="roles">
        <div className="lp-section-head">
          <div className="lp-kicker">Доступ</div>
          <h2>Три роли, разные права</h2>
        </div>
        <div className="lp-roles">
          {ROLES.map(([title, text]) => (
            <div key={title} className="lp-role">
              <h3>{title}</h3>
              <p>{text}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="lp-section lp-limits" id="limits">
        <div className="lp-limits-body">
          <h2>Учебная модель, а не внедрение</h2>
          <p>
            Площадка собрана по открытым материалам: планировка приблизительная,
            операционные данные синтетические, сотрудничество с компанией не
            подтверждено. Порог ожидания 5 минут — демонстрационный.
          </p>
          <p>
            Что это даёт: проверяемый прототип полного контура «событие → состояние
            → интерфейс», на котором видно архитектуру и решения диспетчера.
          </p>
          <a className="lp-cta" href="/login">Посмотреть вживую</a>
        </div>
        <ul className="lp-limits-list">
          <li>синтетические события и метрики</li>
          <li>правило холодного дока — настройка стенда</li>
          <li>аутентификация демонстрационная</li>
          <li>реальные камеры не подключены</li>
        </ul>
      </section>

      <footer className="lp-footer">
        <div>
          <span className="lp-brand"><span className="brand-mark">W</span><span>WareTwin</span></span>
          <p>Учебный проект · цифровой двойник склада</p>
        </div>
        <nav>
          <a href="/login">Вход</a>
          <a href="#product">Возможности</a>
          <a href="#limits">Ограничения</a>
        </nav>
      </footer>
    </div>
  )
}
