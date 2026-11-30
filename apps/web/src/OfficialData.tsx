import { useState } from "react";
import { Link } from "react-router-dom";
import { Database, ExternalLink } from "lucide-react";
import { useApp } from "./context";
import { useApi } from "./api";
import { money, number, date } from "./models";
import { Busy, Empty, Err, External, PageTitle, Tag } from "./ui";

const workStages = { in_progress: "Em andamento", completed: "Concluída", planning: "Em planejamento" };
const schoolNetworks = { state: "Rede estadual", municipal: "Rede municipal" };
type Item = {
  id: string;
  name: string;
  description?: string | null;
  status?: string | null;
  stage?: keyof typeof workStages;
  network?: keyof typeof schoolNetworks;
  inep_id?: string | null;
  contract_amount?: number | null;
  number?: string | null;
  amount?: number | null;
  released?: number | null;
  organization?: string | null;
  source_url?: string;
  updated_at?: string;
  start?: string | null;
  end?: string | null;
};
type Collection = { available: boolean; items: Item[]; total: number | null; notes: string; fetched_at?: string };
type Education = Collection & {
  networks?: Record<keyof typeof schoolNetworks, {total: number | null; stale: boolean; fetched_at?: string | null}>;
};
type FalaBr = {
  notes: string;
  public_dashboard_url: string;
  public_counts: {by_year: Record<string, number>; source_url: string; fetched_at: string; stale: boolean} | null;
};
export type OfficialContext={municipality_code:string;health:Collection;education:Education;works:Collection;funding:Collection;sanitation_management:{available:boolean;notes:string;record:null|{reference_year:string;responded:boolean;information:{code:string;label:string;value:string|number|boolean|null;unit?:string}[]};manifest:Record<string,unknown>};ombudsman:{available:boolean;total:number|null;year?:string;notes:string;source_url?:string;quality?:{unmapped_rows:number};by_type:Record<string,number>;by_status:Record<string,number>};falabr:FalaBr};
const tabs={health:"Saúde",education:"Educação",works:"Obras",funding:"Repasses federais",sanitation_management:"Saneamento",ombudsman:"Ouvidoria"};
type Tab=keyof typeof tabs;

function FederalComplaints({ data }: {data: FalaBr}) {
  const counts = data.public_counts;
  return <>
    <h3>Fala.BR · reclamações a órgãos federais</h3>
    <p>{data.notes}</p>
    {counts ? <>
      <dl className="details">
        {Object.entries(counts.by_year).map(([year, total]) => (
          <div key={year}><dt>{year}</dt><dd>{number(total)}</dd></div>
        ))}
      </dl>
      <p className="muted">Coleta em {date(counts.fetched_at)}{counts.stale ? " · Cópia anterior" : ""}</p>
      <p><External url={counts.source_url}>Dados abertos da CGU</External></p>
    </> : <p>Estatísticas federais indisponíveis nesta versão.</p>}
    <External url={data.public_dashboard_url}>Abrir Painel Resolveu? da CGU <ExternalLink size={14}/></External>
  </>;
}

export default function OfficialData(){
 const {city}=useApp();const q=useApi<OfficialContext>(`/territories/${city.code}/context`);
 const [tab,setTab]=useState<Tab>('health'),[search,setSearch]=useState(''),[page,setPage]=useState(1),[filter,setFilter]=useState("");
 const data=q.data;
 const collection=data&&(['health','education','works','funding'].includes(tab)?data[tab as 'health'|'education'|'works'|'funding']:null);
 const filterOptions = tab === "works" ? workStages : tab === "education" ? schoolNetworks : null;
 const query = search.trim().toLocaleLowerCase();
 const all = (collection?.items || []).filter(item =>
   (!filter || item.stage === filter || item.network === filter) &&
   (!query || [item.name, item.description, item.organization, item.number].some(value => value?.toLocaleLowerCase().includes(query))),
 );
 const pageCount = Math.max(1, Math.ceil(all.length / 20));
 const currentPage = Math.min(page, pageCount);
 const list = all.slice((currentPage - 1) * 20, currentPage * 20);
 return <><PageTitle title="Dados e serviços públicos" description={`Contexto oficial de ${city.name}, com origem, cobertura e período preservados.`}><Link className="btn secondary" to="/fontes"><Database size={16}/>Catálogo de fontes</Link></PageTitle>
 {q.isLoading?<Busy/>:q.error?<Err error={q.error} retry={q.refetch}/>:data&&<>
 <p className="notice">Cadastros e estatísticas oficiais são contexto territorial. Eles não são denúncias nem comprovam, por si, um problema específico.</p>
 <div className="metrics official-metrics">{(['health','education','works','funding'] as const).map(k=><div className="metric" key={k}><div><strong>{data[k].total==null?'—':number(data[k].total)}</strong><span>{k === "health" ? "Unidades com SUS" : k === "works" ? "Obras municipais" : tabs[k]}</span></div></div>)}</div>
 <div className="tab-row" role="tablist" aria-label="Setores de dados oficiais">{Object.entries(tabs).map(([key,name])=><button key={key} role="tab" aria-selected={tab===key} className={'btn '+(tab===key?'primary':'secondary')} onClick={()=>{setTab(key as Tab);setSearch('');setPage(1);setFilter("")}}>{name}</button>)}</div>
 {collection&&<section className="panel prose" role="tabpanel"><h2>{tabs[tab]} · {city.name}</h2><p>{collection.notes}</p>{collection.fetched_at&&<small>Coleta: {date(collection.fetched_at)} · Escala municipal</small>}
 {tab === "funding" && <p>Convênios são acordos que permitem à União repassar dinheiro para um objetivo específico, como reformar uma escola. Aqui você pode consultar a finalidade, o valor do acordo e quanto já foi liberado para beneficiários localizados em {city.name}. A situação das obras municipais aparece na aba Obras.</p>}
 {!collection.available?<Empty title="Dados não disponíveis para este município" text="A integração ainda não possui uma coleta válida para este território." action={false}/>:<>
 {tab === "education" && data.education.networks && (
   <dl className="details">
     {(Object.keys(schoolNetworks) as Array<keyof typeof schoolNetworks>).map(network => {
       const scope = data.education.networks?.[network];
       return <div key={network}><dt>{schoolNetworks[network]}</dt><dd>{scope?.total == null ? "Dados indisponíveis" : number(scope.total)}{scope?.stale ? " · Cópia anterior" : ""}</dd></div>;
     })}
   </dl>
 )}
 <div className="filters">
   <label>Pesquisar cadastro<input value={search} onChange={e=>{setSearch(e.target.value);setPage(1)}} placeholder="Nome ou descrição"/></label>
   {filterOptions && <label>{tab === "works" ? "Situação da obra" : "Rede de ensino"}<select value={filter} onChange={event => {setFilter(event.target.value);setPage(1)}}>
     <option value="">Todas</option>
     {Object.entries(filterOptions).map(([value,label]) => <option key={value} value={value}>{label}</option>)}
   </select></label>}
 </div>
 <p>{number(all.length)} registros neste filtro.</p>
 {list.map(i=><article className="record" key={i.id}><div className="inline-between"><h3>{i.name}</h3>{(i.stage||i.network||i.status)&&<Tag>{i.stage ? workStages[i.stage] : i.network ? schoolNetworks[i.network] : i.status}</Tag>}</div>
 {tab==="health"&&<small>CNES {i.id}{i.updated_at?' · Atualização cadastral '+date(i.updated_at):''}</small>}
 {tab==="education"&&i.inep_id&&<small>Código INEP {i.inep_id}</small>}
 {tab==="works"&&<p>{[i.organization, i.status, i.contract_amount == null ? null : "Valor informado " + money(i.contract_amount)].filter(Boolean).join(" · ")}</p>}
 {tab==="funding"&&<><small>{[i.number && "Convênio " + i.number, i.organization].filter(Boolean).join(" · ")}</small><dl className="details">
   <div><dt>Valor do acordo</dt><dd>{i.amount == null ? "Não informado" : money(i.amount)}</dd></div>
   <div><dt>Valor liberado pela União</dt><dd>{i.released == null ? "Não informado" : money(i.released)}</dd></div>
   {(i.start || i.end) && <div><dt>Vigência</dt><dd>{date(i.start)} a {date(i.end)}</dd></div>}
 </dl></>}
 {i.source_url&&<External url={i.source_url}>Consultar registro oficial</External>}</article>)}
 {!list.length&&<p>Nenhum cadastro corresponde ao filtro.</p>}
 {pageCount > 1&&<div className="actions"><button className="btn secondary" disabled={currentPage===1} onClick={()=>setPage(currentPage-1)}>Anterior</button><span>Página {currentPage} de {pageCount}</span><button className="btn secondary" disabled={currentPage===pageCount} onClick={()=>setPage(currentPage+1)}>Próxima</button></div>}
 </>}
 </section>}
 {tab==='sanitation_management'&&<section className="panel prose" role="tabpanel"><h2>SINISA · Gestão Municipal</h2><p>{data.sanitation_management.notes}</p>{data.sanitation_management.record?<><Tag>Referência {data.sanitation_management.record.reference_year}</Tag><p>Município respondeu à coleta: {data.sanitation_management.record.responded?'Sim':'Não'}</p><dl className="official-information">{data.sanitation_management.record.information.map(i=><div key={i.code}><dt>{i.label}<small>{i.code}{i.unit?' · '+i.unit:''}</small></dt><dd>{i.value==null?'Não informado':String(i.value)}</dd></div>)}</dl></>:<Empty title="Sem declaração municipal importada" text="A ausência não indica inexistência de serviços." action={false}/>}</section>}
 {tab==='ombudsman'&&<section className="panel prose" role="tabpanel"><h2>Ouvidoria estadual · {data.ombudsman.year||'sem período'}</h2><p>{data.ombudsman.notes}</p>{data.ombudsman.available?<><p><strong>{number(data.ombudsman.total||0)}</strong> manifestações com este município informado. Essa contagem não representa problemas cadastrados no INVISIVEL.</p><div className="result-grid">{(['by_type','by_status'] as const).map(k=><div key={k}><h3>{k==='by_type'?'Por tipo':'Por situação'}</h3><dl className="details">{Object.entries(data.ombudsman[k]).map(([name,value])=><div key={name}><dt>{name}</dt><dd>{number(value)}</dd></div>)}</dl></div>)}</div><p>{number(data.ombudsman.quality?.unmapped_rows||0)} registros estaduais sem vínculo municipal ficaram fora das contagens locais.</p>{data.ombudsman.source_url&&<External url={data.ombudsman.source_url}>Fonte estadual</External>}</>:<p>Não há base estadual importada para este município.</p>}<hr/><FederalComplaints data={data.falabr}/></section>}
 </>}
 </>;
}
