import Link from "next/link";
import NeedsFinder from "@/components/NeedsFinder";
import { services, serviceLevels, site } from "@/lib/site";

export default function HomePage() {
  return <div className="new-home">
    <section className="editorial-hero page-width">
      <p className="kicker">Technology support for small business</p>
      <h1>Less IT friction.<br />More room to <span>grow.</span></h1>
      <div className="hero-grid">
        <img src="/network-support.png" width="1536" height="1024" alt="A technician connecting blue Ethernet cables to a network switch" fetchPriority="high" />
        <div className="hero-caption"><p>Practical support, thoughtful security, and a clear plan for your technology.</p><a className="solid-button" href="#find-support">Find your next step</a><small>{site.serviceArea}. {site.remoteArea}.</small></div>
      </div>
    </section>
    <NeedsFinder />
    <section className="page-width specialty-section" id="services">
      <div className="section-intro"><p className="kicker">What we do</p><h2>Support that fits the<br className="desktop-break" /> way you work.</h2></div>
      <div className="editorial-services">{services.map(service => { const Icon = service.icon; return <article key={service.slug}><Icon size={27} aria-hidden="true" /><h3><Link href={`/services/${service.slug}/`}>{service.title}</Link></h3><p>{service.summary}</p><Link className="text-link" href={`/services/${service.slug}/`}>Explore {service.shortTitle}</Link></article>; })}</div>
    </section>
    <section className="approach-band" id="approach"><div className="page-width"><p className="kicker">Our approach</p><h2>Clear advice. A practical plan.<br />A human to call.</h2><div className="approach-grid"><article><h3>Understand</h3><p>We get to know your business, needs, and what’s getting in the way.</p></article><article><h3>Plan</h3><p>We recommend a clear, practical path forward, with scope and responsibilities agreed together.</p></article><article><h3>Support</h3><p>Founder-led service, useful documentation, and plain-English guidance help you move forward.</p></article></div><Link className="light-link" href="/why-lockwood/">Get to know Lockwood IT Solutions</Link></div></section>
    <section className="page-width level-section" id="service-levels"><div className="section-intro"><p className="kicker">Managed services</p><h2>A framework.<br />Room to fit your business.</h2></div><div className="level-grid">{serviceLevels.map(level => <details key={level.name}><summary>{level.name}<span aria-hidden="true">+</span></summary><p>{level.description}</p><ul>{level.includes.map(item => <li key={item}>{item}</li>)}</ul></details>)}</div><p className="scope-note">Final scope and pricing depend on users, devices, locations, risk, existing systems, support expectations, and the tools required. Projects, onboarding, hardware, software licensing, after-hours work, and on-site services are scoped separately. No service level is a compliance guarantee or a promise that incidents cannot occur.</p><Link className="text-link" href="/services/">Compare services and discuss your needs</Link></section>
    <section className="closing-band"><div className="page-width"><h2>Let’s make IT simpler.</h2><Link className="ivory-button" href="/contact/">Start a conversation</Link></div></section>
  </div>;
}
