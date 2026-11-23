'use client';
import {useEffect,useState} from 'react';

export type AccountTerms={version:number;accepted:boolean;terms:string[]};
export function TermsText({terms}:{terms:string[]}){return <details><summary>Termos de uso e privacidade</summary><ul className="audio-policy-terms">{terms.map(term=><li key={term}>{term}</li>)}</ul></details>;}

export function SignupTerms({onChange}:{onChange?:(version:number|null)=>void}={}){
  const [policy,setPolicy]=useState<AccountTerms|null>(null);
  useEffect(()=>{let alive=true;void fetch('/api/terms',{cache:'no-store'}).then(r=>{if(!r.ok)throw new Error();return r.json();}).then(value=>{if(alive)setPolicy(value);}).catch(()=>{});return()=>{alive=false;};},[]);
  return <div>{policy?<><TermsText terms={policy.terms}/><label className="sharing-consent"><input name="accept_terms_version" value={policy.version} type="checkbox" required onChange={e=>onChange?.(e.target.checked?policy.version:null)}/>Li e aceito os termos de uso e privacidade do Ritmo.</label></>:<p role="status">Carregando os termos. Aguarde antes de criar a conta.</p>}</div>;
}

export function ExistingAccountTerms({policy,busy,error,accept}:{policy:AccountTerms;busy:boolean;error:string;accept:()=>void}){
  const [agreed,setAgreed]=useState(false);
  return <main className="auth-page account-terms-page"><section className="auth-form"><div><h1>Termos da sua conta</h1><p>Você já tem uma conta. Leia e aceite uma vez os termos atuais para continuar. Seus dados foram preservados.</p><TermsText terms={policy.terms}/>{error&&<p role="alert">{error}</p>}<label className="sharing-consent"><input type="checkbox" checked={agreed} onChange={event=>setAgreed(event.target.checked)}/>Li e aceito os termos de uso e privacidade do Ritmo.</label><button className="primary" disabled={busy||!agreed} onClick={accept}>Aceitar e continuar</button></div></section></main>;
}
