"use client";
import Image from "next/image";
import Link from "next/link";
import { useState, useRef, useEffect } from "react";
import { usePathname } from "next/navigation";
import { navigation } from "@/lib/site";
export default function SiteHeader() {
 const [open,setOpen]=useState(false); const toggle=useRef<HTMLButtonElement>(null); const pathname=usePathname();
 useEffect(()=>setOpen(false),[pathname]);
 useEffect(()=>{if(!open)return; const close=(event:KeyboardEvent)=>{if(event.key==='Escape'){setOpen(false);toggle.current?.focus();}}; window.addEventListener('keydown',close);return ()=>window.removeEventListener('keydown',close);},[open]);
 return <header className="refined-header"><div className="header-inner"><Link href="/" className="refined-brand" aria-label="Lockwood IT Solutions home"><Image src="/lockwood-mark-approved.png" alt="" width={45} height={45} priority/><span>LOCKWOOD <span className="brand-divider">/</span><span className="brand-subtitle"> IT SOLUTIONS</span></span></Link><nav className="refined-desktop-nav" aria-label="Primary navigation"><Link href="/services/">Services</Link><Link href="/why-lockwood/">Our approach</Link><Link href="/who-we-help/">Who we help</Link><Link href="/support/">Client support</Link></nav><Link className="solid-button header-contact" href="/contact/">Let’s talk</Link><button ref={toggle} className="menu-toggle" onClick={()=>setOpen(!open)} aria-expanded={open} aria-controls="mobile-navigation" aria-label={open?'Close navigation':'Open navigation'}>{open?'Close':'Menu'}</button></div><nav className="refined-mobile-nav" id="mobile-navigation" aria-label="Mobile navigation" hidden={!open}>{navigation.map(item=><Link href={item.href} key={item.href} aria-current={pathname===item.href?'page':undefined} onClick={()=>setOpen(false)}>{item.label}</Link>)}<Link href="/contact/" onClick={()=>setOpen(false)}>Contact</Link></nav></header>;
}
