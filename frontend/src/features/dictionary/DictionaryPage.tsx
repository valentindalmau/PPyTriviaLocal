import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";

type Dataset = { id:string; edition:string; release:string; status:string; entries:number; senses:number; expected_entries:number };
type Sense = { id:string; lemma?:string; definition:string; number:string };
type Session = { id:string; status:string; current:Sense|null; current_index:number; total:number; correct:number; incorrect:number };

export function DictionaryPage() {
  const [datasetId, setDatasetId] = useState(""); const [session, setSession] = useState<Session|null>(null); const [answer, setAnswer] = useState(""); const [result, setResult] = useState<string|null>(null);
  const datasets = useQuery({ queryKey:["dictionary-datasets"], queryFn:()=>api<Dataset[]>("/dictionary/datasets") });
  const start = useMutation({ mutationFn:(mode:string)=>api<Session>(`/dictionary/${mode === "study" ? "study" : "practice"}/sessions`, {method:"POST", body:JSON.stringify({dataset_id:datasetId, mode, limit:20})}), onSuccess:setSession });
  const answerMutation = useMutation({ mutationFn:()=>api<{correct:boolean; expected:string; session:Session}>(`/dictionary/practice/sessions/${session!.id}/answer`, {method:"POST",body:JSON.stringify({answer})}), onSuccess:(data)=>{setResult(data.correct?"Correcto":"Incorrecto");setSession(data.session);setAnswer("")} });
  const seen = useMutation({ mutationFn:()=>api<Session>(`/dictionary/study/sessions/${session!.id}/seen`, {method:"POST"}), onSuccess:setSession });
  return <div className="page"><header className="page-header"><span className="eyebrow">Diccionario</span><h1>Estudiar el DLE, artículo por artículo.</h1><p>Corpus versionado, acepciones independientes y progreso local. El conector es no oficial.</p></header>
    <section className="panel"><div className="panel__header"><div><span className="eyebrow">Corpus e importación</span><h2>Elegí un dataset</h2></div></div><select value={datasetId} onChange={e=>setDatasetId(e.target.value)}><option value="">Seleccionar…</option>{datasets.data?.map(d=><option key={d.id} value={d.id}>{d.edition} · {d.release} · {d.entries} artículos · {d.status}</option>)}</select>{datasets.data?.length===0&&<p className="panel__empty">Todavía no hay corpus. Importá un JSON mediante la API local.</p>}<div className="button-row"><button className="button" disabled={!datasetId||start.isPending} onClick={()=>start.mutate("study")}>Estudiar</button><button className="button button--secondary" disabled={!datasetId||start.isPending} onClick={()=>start.mutate("practice")}>Práctica simple</button></div></section>
    {session&&<section className="panel"><div className="panel__header"><div><span className="eyebrow">Sesión {session.status}</span><h2>{session.current?.lemma ?? "Sesión terminada"}</h2></div><span>{session.current_index}/{session.total}</span></div>{session.current&&<><p className="dictionary-definition">{session.current.definition}</p>{result&&<p role="status">{result} · respuesta: <strong>{session.current.lemma}</strong></p>}{datasets.data&&<div className="button-row">{session.current.lemma&&<button className="button" onClick={()=>seen.mutate()}>Ya lo estudié</button>}<form onSubmit={e=>{e.preventDefault();answerMutation.mutate()}}><input aria-label="Respuesta" value={answer} onChange={e=>setAnswer(e.target.value)} placeholder="Escribí el lema"/><button className="button" type="submit">Responder</button></form></div>}</>}</section>}
  </div>;
}
