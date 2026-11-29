import { Link } from "react-router-dom";
import { ArrowUpRight, Database } from "lucide-react";
import { useApi } from "./api";
import { date, number, type DataSource } from "./models";
import { Busy, Empty, Err, External, PageTitle, Tag } from "./ui";
export function Sources() {
  const q = useApi<DataSource[]>("/sources");
  return (
    <>
      <PageTitle
        title="Fontes de dados"
        description="Origem, cobertura e atualização dos dados utilizados no observatório."
      />
      <section className="source-grid">
        {q.isLoading ? (
          <Busy />
        ) : q.error ? (
          <Err error={q.error} retry={q.refetch} />
        ) : q.data?.length ? (
          q.data.map((s) => (
            <article className="panel prose" key={s.id}>
              <div className="inline-between">
                <span className="metric-icon forest">
                  <Database size={19} />
                </span>
                <Tag tone={s.status === "active" && !s.stale ? "green" : "amber"}>
                  {s.stale ? "Cache anterior" : {
                    active: "Disponível",
                    requires_configuration: "A configurar",
                    unavailable: "Indisponível",
                  }[s.status] || s.status}
                </Tag>
              </div>
              <h2>{s.name}</h2>
              <small>{s.organization}</small>
              <p>{s.description}</p>
              <dl className="details">
                <dt>Referência</dt>
                <dd>{s.reference || "Indisponível"}</dd>
                <dt>Escala</dt>
                <dd>
                  {s.granularity === "municipality"
                    ? "Municipal"
                    : s.granularity || "Indisponível"}
                </dd>
                <dt>Última coleta</dt>
                <dd>{date(s.last_synced)}</dd>
                <dt>Registros</dt>
                <dd>
                  {s.records == null ? "Indisponível" : number(s.records)}
                </dd>
              </dl>
              {s.notes && <p>{s.notes}</p>}
              <External url={s.url}>Consultar fonte</External>
            </article>
          ))
        ) : (
          <Empty
            title="Catálogo de fontes indisponível"
            text="Nenhuma fonte foi carregada no catálogo."
            action={false}
          />
        )}
      </section>
    </>
  );
}
const content = {
  metodologia: {
    title: "Metodologia",
    desc: "Como ler e interpretar os dados do território.",
    sections: [
      ["Registros e dossiês", "A Ouvidoria estadual do ES publica metadados de manifestações. Agrupamos as reclamações selecionadas por município informado, órgão, assunto e ano. Cada dossiê pode reunir vários registros sobre o mesmo tema."],
      ["Localização e situação", "O mapa marca pontos com coordenadas disponíveis. Registros que só identificam o município aparecem na lista. A situação da manifestação descreve o atendimento administrativo. A resolução do problema depende de evidência própria."],
      ["Atualização", "A coleta automática consulta as fontes em dias sucessivos. Quando uma base muda, o observatório publica o novo recorte validado. As fichas informam o período e a data da coleta publicada."],
    ],
  },
  sobre: {
    title: "Sobre o INVISIVEL",
    desc: "Dados públicos para entender o lugar onde você vive.",
    sections: [
      ["Entenda seu território", "Escolha um município e explore indicadores, serviços, obras e registros oficiais. Abra um dossiê para consultar os dados e sua origem."],
      ["Cobertura", "A navegação utiliza códigos do IBGE. Serra e Vitória são os municípios piloto, e cada fonte informa sua cobertura."],
      ["Acompanhe e participe", "O observatório é aberto. Para registrar uma manifestação e obter um protocolo, procure a ouvidoria responsável pelo serviço."],
    ],
  },
  privacidade: {
    title: "Privacidade",
    desc: "Consulta aberta e uso de dados oficiais.",
    sections: [
      ["Dados publicados", "A coleta de reclamações usa metadados públicos como assunto, órgão e situação. A plataforma publica os campos necessários para entender o recorte."],
      ["Armazenamento no dispositivo", "O aplicativo guarda os arquivos da interface para abrir sem conexão. A consulta das bases precisa de internet."],
      ["Canais externos", "Os formulários e o acompanhamento de protocolos ficam nos canais oficiais. Consulte a política de privacidade de cada órgão."],
    ],
  },
  participar: {
    title: "Canais oficiais",
    desc: "Encontre a ouvidoria responsável, registre sua manifestação e acompanhe pelo protocolo.",
    sections: [],
  },
};
const channels = [
  ["Serra", "Serviços municipais de Serra", "https://serra.es.gov.br/pagina/ouvidoria"],
  ["Espírito Santo", "Serviços e órgãos do governo estadual", "https://ouvidoria.es.gov.br/"],
  ["Fala.BR", "Manifestações e acesso à informação no âmbito federal", "https://falabr.cgu.gov.br/"],
  ["Painel Resolveu?", "Consulte estatísticas públicas de ouvidoria", "https://centralpaineis.cgu.gov.br/visualizar/resolveu"],
];
export function Info({ page }: { page: keyof typeof content }) {
  const data = content[page];
  return (
    <>
      <PageTitle title={data.title} description={data.desc} />
      {page === "participar" ? (
        <section className="source-grid" aria-label="Ouvidorias e painéis">
          {channels.map(([name, description, url]) => (
            <article className="panel prose" key={name}>
              <h2>{name}</h2>
              <p>{description}</p>
              <External url={url}>Abrir canal oficial</External>
            </article>
          ))}
        </section>
      ) : (
        <section className="panel prose article">
          {data.sections.map(([heading, description]) => (
            <section key={heading}>
              <h2>{heading}</h2>
              <p>{description}</p>
            </section>
          ))}
          <Link className="btn secondary" to="/fontes">
            Consultar fontes <ArrowUpRight size={15} />
          </Link>
        </section>
      )}
    </>
  );
}
