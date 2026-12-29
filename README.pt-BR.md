# Hands-on | Coordenação multiagente e gestão de estado com Amazon Bedrock Converse, Lambda e DynamoDB

[English](README.md) · **TravelPilot** · AIP-C01 · Skill 2.1.1 · 45–60 min

Quando um casal pede uma cotação de viagem, quem atende precisa combinar dois preços que funcionam de formas diferentes. A companhia aérea cobra por passageiro. Já o hotel pode cobrar uma única diária pelo quarto do casal.

Com a proposta em mãos, o cliente pergunta “E se a gente ficar só duas noites?”. O que precisa mudar na conta? E se ele voltar amanhã para outra viagem, quais informações ainda faz sentido lembrar?

Em um sistema multiagente, um supervisor pode distribuir partes de uma solicitação entre especialistas. Vamos usar o Amazon Bedrock para interpretar o pedido e o AWS Lambda para coordenar as etapas. Você vai acompanhar a diferença entre levar dados para a próxima pergunta e guardar uma preferência no DynamoDB.

## Conhecendo o TravelPilot

O TravelPilot é um assistente de treinamento de uma agência fictícia. Você vai preparar uma viagem de cinco dias de São Paulo a Salvador para duas pessoas no mesmo quarto. Elas têm R$ 5.000 para as passagens de ida e volta e **quatro noites** de hospedagem. Vamos cotar a viagem, reduzir a estadia, salvar uma preferência de café da manhã e testar um orçamento que não cobre nem as passagens.

O próprio console serve de interface. As chamadas à AWS são reais. Os preços em reais são fictícios e não há reservas, consulta a companhias aéreas ou dados pessoais.

**Por que usar a API Converse?** A conta do teste não podia criar [Bedrock Agents Classic](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html). Aqui, quatro papéis lógicos usam instruções diferentes no mesmo modelo Nova Lite. A função Lambda supervisora chama o modelo e controla as rotas em Python. O próprio código monta o registro das ações. Você não precisa configurar Agents Classic ou AgentCore.

## Arquitetura de supervisão com Lambda e Bedrock Converse

![Chamadas e permissões em uma conta AWS](architecture/1-pt.png)

*Chamadas e permissões em uma conta AWS*

1. Um teste no console ou o cliente no CloudShell envia a pergunta ao supervisor.
2. O supervisor chama Converse para identificar a tarefa. Se for uma cotação, o código executa Flight, Hotel e Budget nessa ordem. Cada especialista tem sua própria chamada ao modelo.
3. Três funções Lambda atuam como ferramentas de dados e cálculo. A supervisora não pode consultar a tabela diretamente.
4. Flight lê a rota. Budget faz a conta com números inteiros e não precisa acessar o banco.
5. Hotel consulta as diárias e o perfil. Só o papel dessa ferramenta pode gravar na chave do perfil.

[Diagrama compacto em Mermaid](architecture/mermaid.md)

## Pré-requisitos
- [ ] Entre em uma conta de testes da AWS com uma identidade IAM. Selecione **US East (N. Virginia)**, `us-east-1`, e mantenha essa região até o fim.
- [ ] Confira o acesso ao CloudShell, Nova Lite v1 sob demanda, Lambda, DynamoDB e CloudWatch Logs. Você precisa listar, criar e remover os recursos do lab, criar papéis IAM com políticas embutidas e passá-los ao Lambda. Use o console no navegador do computador.
- [ ] Use apenas dados fictícios. O perfil compartilhado e os logs servem para uma pessoa praticar por vez. Você não precisa instalar CLI, publicar um site ou criar uma stack do CloudFormation.

**Custo estimado** em us-east-1, dezembro de 2026, inferior a US$ 1 para uma rodada curta com estas entradas. A estimativa não limita a cobrança. Confira os preços de [Bedrock](https://aws.amazon.com/bedrock/pricing/), [Lambda](https://aws.amazon.com/lambda/pricing/), [DynamoDB](https://aws.amazon.com/dynamodb/pricing/on-demand/) e [CloudWatch](https://aws.amazon.com/cloudwatch/pricing/). Dados e logs permanecem armazenados até a exclusão.

## Conhecendo a estrutura do projeto

Comece pelo [lab.py](code/lab.py) para entender o que os comandos do console criam e removem. Em [supervisor.py](code/supervisor.py), procure a chamada `bed.converse` e as condições que escolhem as ferramentas. No [tool.py](code/tool.py), confira como o código calcula o gasto sem depender da matemática do modelo. Compare os [eventos](https://github.com/higorbarbosa/hands-on-bedrock-multi-agent-travelpilot/tree/main/inputs) 2 e 3. Só a continuação envia explicitamente os detalhes da viagem anterior.

```text
📂 travelpilot211/
├── 📄 code/lab.py           → setup, team, test, audit, cleanup
├── 📄 code/supervisor.py    → Converse + Lambda Invoke
├── 📄 code/tool.py          → Flight, Hotel, Budget
└── 📂 inputs/               → budget.json, test-1…6.json, unconfirmed.json
```

### ☁️ O que você vai criar?

| Recurso AWS | Nome | Finalidade |
| --- | --- | --- |
| Tabela DynamoDB | TravelPilot211 | Rota, diárias e perfil opcional. |
| Função Lambda | TravelPilot211-Flight | Consulta o preço de ida e volta. |
| Função Lambda | TravelPilot211-Hotel | Consulta as diárias e pode atualizar demo-01. |
| Função Lambda | TravelPilot211-Budget | Calcula total e saldo. |
| Função Lambda | TravelPilot211-Supervisor | Distribui pedidos e valida resultados. |
| Papéis IAM | TravelPilot211 + Flight, Hotel, Budget, Planner | Quatro papéis de execução, cada um com uma política embutida. |
| Grupos do CloudWatch Logs | /aws/lambda/TravelPilot211-… | Um grupo por função. |

O primeiro comando que cria recursos é `setup`. Ele prepara as ferramentas. O comando `team` adiciona a supervisora. A primeira inferência cobrada ocorre ao testar a supervisora. Guarde o arquivo gerado `lab-state.json` em privado, sem alterações, até a limpeza.

## Passo a passo pelo console

### 1. Abra o console e prepare os arquivos

No Amazon Bedrock você pode encontrar **Agents (classic)**. O aviso abaixo explica por que vamos chamar o modelo pela API. Pode pular o assistente de criação de agentes.

![Aviso de disponibilidade do Agents Classic](images/infra-console-01.png)

*Aviso de disponibilidade do Agents Classic*

[Baixe travelpilot211.zip](https://raw.githubusercontent.com/higorbarbosa/hands-on-bedrock-multi-agent-travelpilot/main/travelpilot211.zip). Mantenha o arquivo compactado. Na busca da AWS abra **CloudShell** e aguarde o terminal. Clique em **Actions → Upload file** e selecione o ZIP. O CloudShell já inclui Python e Boto3 e mantém sua pasta pessoal entre sessões nessa região.

![Opção Upload file no menu Actions](images/infra-create-02.png)

*Opção Upload file no menu Actions*

Execute a partir da pasta inicial. Se a pasta já existir, confira o conteúdo antes de continuar. Não reutilize o arquivo de estado de outra execução.

```bash
mkdir travelpilot211 && cd travelpilot211 && unzip -q ~/travelpilot211.zip && ls && ls code && ls inputs
```

![Três scripts e oito eventos de exemplo](images/infra-create-03.png)

*Três scripts e oito eventos de exemplo*

Confira se os nomes estão livres. As quatro contagens precisam estar zeradas. Se algum valor for positivo, pare e identifique o responsável antes de fazer alterações.

```bash
python3 code/lab.py audit
```

![Inventário inicial](images/infra-verify-04.png)

*Inventário inicial*

### 2. Crie as ferramentas e confira o catálogo

Execute as duas etapas abaixo uma vez. A segunda só começa se a primeira terminar sem erro. Reserve cerca de um minuto para a propagação das permissões do IAM. Deixe o CloudShell aberto e use outra aba para os serviços.

```bash
python3 -u code/lab.py setup && python3 -u code/lab.py team
```

![As três ferramentas ficam ativas antes da supervisora](images/infra-create-05.png)

*As três ferramentas ficam ativas antes da supervisora*

Abra **DynamoDB → Tables**. Escolha **TravelPilot211**. A capacidade sob demanda atende bem a esse teste curto com poucas consultas.

![Tabela do exercício no console](images/infra-console-06.png)

*Tabela do exercício no console*

Confira a chave de partição `id` do tipo String. Cada registro tem um identificador próprio.

![Detalhes e chave da tabela](images/infra-console-07.png)

*Detalhes e chave da tabela*

Clique em **Explore table items → Scan → Run**. Devem aparecer dois itens. GRU-SSA guarda a passagem de ida e volta. SSA contém as duas opções de hospedagem. Ainda não existe perfil do cliente.

![Catálogo antes de salvar a preferência](images/infra-console-08.png)

*Catálogo antes de salvar a preferência*

Abra **SSA → JSON view**. Confira as tarifas e saia sem salvar. Mar custa R$ 380 sem café da manhã. Sol custa R$ 460 com café. Ambos acomodam duas pessoas.

![Duas tarifas para um quarto compartilhado](images/infra-console-09.png)

*Duas tarifas para um quarto compartilhado*

### 3. Teste o cálculo antes de usar IA

Abra **Lambda → Event Functions** e filtre por TravelPilot211. A primeira captura mostra as ferramentas durante a configuração. Quando team termina, aparece uma quarta função.

![Funções Flight, Hotel e Budget](images/infra-console-10.png)

*Funções Flight, Hotel e Budget*

Selecione **TravelPilot211-Budget → Test**. Vamos executar a ferramenta diretamente, sem chamar o modelo.

![Aba Test da ferramenta de orçamento](images/infra-console-11.png)

*Aba Test da ferramenta de orçamento*

Abra [budget.json](inputs/budget.json) e copie o conteúdo para **Event JSON**, substituindo o exemplo. Use um evento sem salvar. Os parâmetros indicam passageiros, noites, tarifa por pessoa, diária do quarto e orçamento total. Clique em **Test**.

![Valores da cotação para duas pessoas](images/infra-create-12.png)

*Valores da cotação para duas pessoas*

Expanda **Details** e leia o campo body. Duas passagens custam R$ 1.700. Quatro diárias custam R$ 1.520. Dos R$ 5.000 disponíveis, sobram R$ 1.780. Guarde essa conta para comparar com a resposta dos agentes.

![Total confirmado de R$ 3.220](images/infra-verify-13.png)

*Total confirmado de R$ 3.220*

### 4. Acompanhe um pedido pela função supervisora

Volte ao CloudShell e aguarde a última função ficar ativa antes de testar. O comando `team` já foi executado na sequência do `setup`.

![Implantação concluída](images/infra-create-14.png)

*Implantação concluída*

Atualize a lista do Lambda. Abra a função supervisora, que vai receber os seis pedidos.

![As quatro funções do AWS Lambda](images/infra-console-15.png)

*As quatro funções do AWS Lambda*

Em **Configuration → General configuration**, confira o tempo limite. Como a supervisora pode fazer várias chamadas ao modelo em sequência, ela tem 90 segundos para responder.

![Tempo limite e memória da supervisora](images/infra-console-16.png)

*Tempo limite e memória da supervisora*

Abra **Permissions** e selecione Amazon Bedrock no resumo de recursos. A API Converse usa a permissão `bedrock:InvokeModel`. Confira qual modelo o papel permite invocar.

![Acesso ao Amazon Nova Lite](images/infra-console-17.png)

*Acesso ao Amazon Nova Lite*

Mude para AWS Lambda e compare os três destinos com as ferramentas que você criou. É por essas chamadas que a supervisora consulta os valores do catálogo de exemplo.

![As três funções que a supervisora pode invocar](images/infra-console-18.png)

*As três funções que a supervisora pode invocar*

#### Quanto custa uma passagem?

Vamos começar com uma pergunta simples. A supervisora consegue consultar a passagem sem pesquisar hospedagem? Em **Test**, crie um evento privado, substitua o JSON pelo conteúdo do [teste 1](inputs/test-1.json) e clique em **Test**.

![Consulta de passagem no console do Lambda](images/infra-console-19.png)

*Consulta de passagem no console do Lambda*

Abra **Details**. Procure a tarifa de R$ 850 e veja quais ferramentas aparecem em `trace`. Essa lista registra os eventos da aplicação.

![Somente a passagem foi consultada](images/infra-verify-20.png)

*Somente a passagem foi consultada*

No CloudShell, na pasta em que você descompactou o ZIP, repita o pedido. O script organiza as etapas na tela para facilitar a comparação com o próximo teste.

```bash
python3 code/lab.py test 1
```

![Resultado da consulta no CloudShell](images/infra-verify-21.png)

*Resultado da consulta no CloudShell*

#### Dá para duas pessoas viajarem com R$ 5.000?

Agora inclua quatro noites em um quarto compartilhado. Tente prever o total com os valores da etapa 3 e execute o [teste 2](inputs/test-2.json).

```bash
python3 code/lab.py test 2
```

![Cotação completa e dados de sessão devolvidos ao cliente](images/infra-verify-22.png)

*Cotação completa e dados de sessão devolvidos ao cliente*

Por que as três ferramentas entraram em cena desta vez? Quando o Nova identifica um pedido de cotação completa, o código Python segue uma sequência definida.

![Como a cotação é montada](architecture/2-pt.png)

*Como a cotação é montada*

1. A supervisora pede ao Nova Lite que identifique a tarefa e extraia os dados da viagem.
2. Flight consulta a tarifa. Duas passagens saem por R$ 1.700.
3. Hotel encontra o Mar por R$ 380 a diária. Quatro noites custam R$ 1.520 pelo quarto.
4. Budget soma os valores em Python e compara o total com o limite.
5. A supervisora confere a classificação do modelo e devolve o total de R$ 3.220, com saldo de R$ 1.780.

### 5. Do que o TravelPilot se lembra?

Pergunte “E se ficarmos só duas noites?”. O cliente guardou a sessão anterior em `lab-state.json` e a envia com o [teste 3](inputs/test-3.json). Rode o teste 2 pelo CloudShell antes, mesmo que já tenha usado o JSON no Lambda.

```bash
python3 code/lab.py test 3
```

![Duas diárias a menos economizam R$ 760](images/infra-verify-23.png)

*Duas diárias a menos economizam R$ 760*

O total cai para R$ 2.460. Foi o cliente que enviou os dados que faltavam na pergunta. E quando a pessoa volta outro dia com a sessão vazia? Acompanhe os dois caminhos.

![Contexto da sessão e preferências salvas](architecture/3-pt.png)

*Contexto da sessão e preferências salvas*

1. O pedido 2 devolve o número de pessoas, as noites e o limite.
2. O cliente reenvia esses dados junto com a mudança para duas noites.
3. Em outro pedido, a pessoa precisa confirmar que deseja salvar a preferência por café da manhã antes que Hotel possa gravá-la.
4. Hotel grava a preferência em `demo-01` no DynamoDB.
5. Em outra visita, Hotel pode consultar esse item mesmo sem o histórico da sessão.

#### Tente salvar a mesma preferência duas vezes

Faça a primeira tentativa sem confirmação. Por padrão, o script omite esse campo. Confira se apareceu `CONFIRM_REQUIRED` antes de continuar.

```bash
python3 code/lab.py test 4
```

![Gravação interrompida até a confirmação](images/infra-verify-24.png)

*Gravação interrompida até a confirmação*

Agora autorize a alteração. Compare [o evento confirmado](inputs/test-4.json) com [a primeira tentativa](inputs/unconfirmed.json). O campo simula um clique de confirmação. Em produção, a aplicação precisaria autenticar o viajante e vincular a autorização àquela mudança.

```bash
python3 code/lab.py test 4 --confirm
```

![Preferência por café da manhã salva](images/infra-verify-25.png)

*Preferência por café da manhã salva*

Volte a **DynamoDB → Explore table items**, selecione a tabela do laboratório e use **Scan → Run**. Procure um terceiro item ao lado dos dois registros do catálogo.

![Catálogo e perfil do viajante](images/infra-console-26.png)

*Catálogo e perfil do viajante*

Abra `demo-01` na visualização JSON. Localize o valor `yes` e mantenha o item como está para os dois últimos testes.

![Preferência registrada para demo-01](images/infra-verify-27.png)

*Preferência registrada para demo-01*

#### Uma nova visita

Na aba **Test** da supervisora, cole o [teste 5](inputs/test-5.json). Leia a pergunta antes de executar. Ela pede um hotel que atenda à preferência salva sem dizer qual é essa preferência.

![Consulta de hospedagem sem sessão](images/infra-console-28.png)

*Consulta de hospedagem sem sessão*

Clique em **Test** e abra **Details**. Por que o Sol apareceu no lugar do Mar? A diária de R$ 460 inclui café da manhã.

![O Sol atende à preferência salva](images/infra-verify-29.png)

*O Sol atende à preferência salva*

Repita o pedido no CloudShell. Compare a sessão vazia com a consulta ao perfil registrada no fluxo.

```bash
python3 code/lab.py test 5
```

![Consulta ao perfil com a sessão vazia](images/infra-verify-30.png)

*Consulta ao perfil com a sessão vazia*

Por fim, o [teste 6](inputs/test-6.json) reduz o limite para R$ 500. Só as passagens já ultrapassam esse valor. Confira se o TravelPilot mostra quanto falta sem retirar o café da manhã por conta própria.

```bash
python3 code/lab.py test 6
```

![OVER_BUDGET — total de R$ 3.540, R$ 3.040 acima do limite](images/infra-verify-31.png)

*OVER_BUDGET — total de R$ 3.540, R$ 3.040 acima do limite*

### 6. Confira as evidências no CloudWatch

Abra a supervisora no Lambda e escolha **Monitor**. Comece pelas invocações e pelos erros. Uma execução bem-sucedida pode devolver uma viagem acima do orçamento.

![Métricas de invocação do Lambda](images/infra-verify-32.png)

*Métricas de invocação do Lambda*

Escolha **View CloudWatch logs** e abra o fluxo de logs mais recente. Se faltar algum pedido, confira os outros fluxos e amplie o intervalo de tempo.

![Fluxos de logs da supervisora](images/infra-console-33.png)

*Fluxos de logs da supervisora*

Filtre por `"Budget calculate"`, incluindo as aspas. Compare os três cálculos. Na segunda cotação, mudou o número de noites. Na última, mudaram a tarifa do quarto e o limite de gastos.

![Cálculos das três cotações](images/infra-verify-34.png)

*Cálculos das três cotações*

Troque o filtro por `"Supervisor"`. Compare a tarefa escolhida para uma passagem com a da cotação completa. Esses registros vêm da aplicação. Use apenas dados fictícios no exercício.

![Decisões de roteamento registradas pela supervisora](images/infra-verify-35.png)

*Decisões de roteamento registradas pela supervisora*

#### Se o resultado for diferente

- **AccessDenied** — Confira a região, o acesso ao modelo e o papel de execução. As permissões de um papel novo podem levar alguns instantes para entrar em vigor.

- **REVIEW** — Abra [o código da supervisora](code/supervisor.py) e compare o último evento com as validações. As respostas do modelo podem variar. Repita a entrada original antes de mudar as regras.

- **Hotel inesperado** — Confira o perfil salvo. Reiniciar o CloudShell preserva os dados no DynamoDB. Para recomeçar do zero, faça a limpeza e use uma pasta nova.

### 7. Remova os recursos do laboratório

Na mesma pasta, confira o inventário. Mantenha o arquivo `lab-state.json` até concluir a limpeza. O laboratório completo tem quatro funções, uma tabela, quatro papéis e quatro grupos de logs.

```bash
python3 code/lab.py audit
```

![Inventário antes da limpeza](images/infra-cleanup-36.png)

*Inventário antes da limpeza*

Confirme que os recursos pertencem ao seu exercício. Ao apagar a tabela, você também remove o perfil de exemplo. Execute os comandos abaixo e aguarde até que as quatro contagens estejam zeradas.

```bash
python3 -u code/lab.py cleanup
python3 code/lab.py audit
```

![Inventário final sem recursos do laboratório](images/infra-cleanup-37.png)

*Inventário final sem recursos do laboratório*

Se alguma contagem continuar positiva, confira o serviço correspondente antes de apagar os arquivos locais. Depois da verificação, remova apenas a pasta e o ZIP criados por você. Confira cada pedido de confirmação.

```bash
cd "$HOME" && rm -ri travelpilot211 travelpilot211.zip
```

## Dicas para o exame

- Se a questão mencionar uma pergunta de acompanhamento, identifique quem fornece os valores anteriores. Para uma visita futura, procure um armazenamento persistente associado à identidade do usuário.

- Diferencie roteamento, permissões da ferramenta e consentimento. Escolher Hotel, por si só, não autoriza uma gravação.

## Resumo e conclusão

A pergunta que melhor mostra como o TravelPilot funciona é “E se ficarmos só duas noites?”. A rota já estava definida no catálogo e o cliente reenviou o número de viajantes e o orçamento. Na visita seguinte, a preferência por café da manhã veio de outro lugar, o perfil no DynamoDB.

Ao desenhar um sistema parecido, comece com um pedido e siga cada valor até a origem. Deixe o modelo interpretar a pergunta, mantenha o cálculo e as regras de gravação no código e acrescente outro especialista quando souber explicar qual tarefa ele vai assumir.
