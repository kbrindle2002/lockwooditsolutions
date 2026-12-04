"use client";
import { useState } from "react";
import Link from "next/link";
const needs = [
  { title: "Something isn’t working", description: "Start with scheduled technical support for devices, applications, Microsoft 365, and everyday business technology issues.", href: "/services/technical-support/", action: "Explore technical support" },
  { title: "We need stronger security", description: "Review risks, identity protection, and practical improvements that fit your business environment.", href: "/services/cybersecurity/", action: "Explore cybersecurity" },
  { title: "We’re ready for an upgrade", description: "Get structured planning and coordination for technology upgrades, deployments, and migrations.", href: "/services/it-project-management/", action: "Explore IT project management" },
];
export default function NeedsFinder() {
  const [selected, setSelected] = useState<number | null>(0);
  return <section className="finder-band" id="find-support"><div className="page-width"><p className="kicker">Start here</p><h2>What’s getting in your way?</h2><div className="needs-list">{needs.map((need, index) => <div className={`need-item ${selected === index ? "is-selected" : ""}`} key={need.title}><h3><button type="button" aria-expanded={selected === index} aria-controls={`need-panel-${index}`} id={`need-trigger-${index}`} onClick={() => setSelected(selected === index ? null : index)}>{need.title}<span aria-hidden="true">{selected === index ? "−" : "+"}</span></button></h3><div id={`need-panel-${index}`} role="region" aria-labelledby={`need-trigger-${index}`} hidden={selected !== index}><p>{need.description}</p><Link href={need.href}>{need.action}</Link></div></div>)}</div><p className="finder-footnote">Already a client? <Link href="/support/">Visit client support</Link>.</p></div></section>;
}
