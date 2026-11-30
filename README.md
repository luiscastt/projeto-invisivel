# INVISIVEL

[Abra o observatório](https://projeto-invisivel.vercel.app/). Escolha um município para explorar o mapa, os dossiês de reclamações oficiais, os indicadores, as obras e os serviços públicos. Toda a consulta é aberta. A página **Canais oficiais** encaminha quem deseja registrar uma manifestação ou acompanhar um protocolo.

Em Serra, o recorte inicial de 2025–2026 reuniu **3.418 reclamações oficiais em 124 dossiês**. Os totais do site refletem a versão publicada mais recente. Cada dossiê agrupa registros por tema, órgão, município declarado e ano. Quando a fonte informa apenas o município, o dossiê aparece na lista. A situação administrativa da manifestação é apresentada conforme a fonte.

## Dados e cobertura

| Fonte | Uso |
| --- | --- |
| IBGE | Municípios, malhas e indicadores demográficos |
| CNES | Estabelecimentos ativos com atendimento ambulatorial pelo SUS declarado nos municípios piloto |
| Prefeituras da Serra e de Vitória | Escolas municipais e obras municipais |
| Portal da Transparência | Convênios federais com beneficiários no município e valores do acordo e da liberação |
| SEDU/ES e SINISA | Escolas estaduais e gestão municipal do saneamento |
| SECONT/ES | Agregados e dossiês temáticos a partir de reclamações públicas |
| CGU | Estatísticas municipais de reclamações federais do Fala.BR e acesso ao Painel Resolveu? |

As fichas informam cobertura e data da coleta publicada. Veja o [método dos dossiês](docs/data-sources/reported-problems.md), [ouvidoria e educação](docs/data-sources/ouvidoria-educacao.md) e [SINISA](docs/data-sources/sinisa-2024.md).

Obras são agrupadas em **Em andamento**, **Concluída** e **Em planejamento** conforme a situação oficial. Na Serra, o Portal de Obras sustenta as categorias de execução e conclusão, e o GeoSerra fornece o recorte de planejamento de escolas municipais. Em Vitória, as três situações vêm da camada Obras Públicas do GeoWeb. A aba **Repasses federais** explica como consultar a finalidade de um convênio e o valor liberado.

## Atualização automática

O workflow **Atualizar fontes oficiais** roda diariamente, às 06h23 de Brasília, sujeito ao agendamento do GitHub. Ele consulta as fontes conectadas, incluindo novas edições anuais compatíveis no catálogo da ouvidoria estadual. Quando a coleta falha, preserva o recorte anterior da fonte afetada e publica as alterações disponíveis na branch principal. A integração Git da Vercel publica a nova versão, e o backend reconcilia os dossiês com o banco. Mudanças em documentos sem API compatível, como a planilha SINISA, exigem nova importação.

O Portal da Transparência usa o secret de repositório `PORTAL_TRANSPARENCIA_API_KEY` na coleta agendada. A coleta do Fala.BR usa as duas edições anuais mais recentes no [arquivo público mensal da CGU](https://www.gov.br/cgu/pt-br/acesso-a-informacao/dados-abertos/arquivos/ouvidoria). Guarda somente as contagens de reclamações dirigidas à esfera federal, por ano e município declarado para o fato. O arquivo é baixado novamente quando a CGU publica outra versão. A API operacional do Fala.BR exige autorização da CGU, credenciais da aplicação e usuário de serviço ativo.

Para executar a mesma coleta localmente, utilize `npm run refresh:data`. A saída vai para `data/official/`. Revise os dados e manifestos antes de versionar uma coleta manual.

## Desenvolvimento

A aplicação usa React, TypeScript, Vite e MapLibre na interface, FastAPI e SQLAlchemy no backend, e PostgreSQL no Supabase em produção. O ambiente de desenvolvimento pode usar SQLite. A implantação Vercel tem serviços separados para interface e API no mesmo domínio.

```powershell
npm run setup
npm test
npm run test:e2e
npm start
```

Abra `http://127.0.0.1:8000`. O modo de consulta é padrão e não exige credenciais de login. O PostgreSQL de produção permanece protegido. A suíte conserva testes de regressão dos dados e dos contratos legados, enquanto os testes de navegador exercitam o observatório aberto.

[Roteiro para o vídeo](docs/apresentacao-mvp.md) · [Contrato da API](docs/api-contract.md) · [Infraestrutura Vercel](docs/vercel.md)
