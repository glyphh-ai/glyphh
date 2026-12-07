# The Enterprise AI Architecture, written out

Everything the 3D page shows, as text. Product names were checked on 2026-12-07; this field moves fast, so check a name before you rely on it.

Generated from `site/architecture.json` by `tools/build-docs.mjs`. Edit the JSON, not this file.

## The stack at a glance

Read it bottom to top: each layer stands on the one below it.

```
07  FRONTIER LABS & HARNESSES    The models, and the harnesses people and agents work in.
06  AGENT PLATFORMS              Where agents are built, run and managed.
05  MODELS & HOSTING             Where models are served, tuned and routed to, and where apps run.
04  TRUST LAYER                  Every call is identified, checked, routed and logged.
03  SEMANTIC & CONTEXT LAYER     What the data means, in words an agent can use.
02  INTEGRATION & ETL            How data and actions move between systems.
01  DATA                         Where the business actually lives.
```

## The views

- **Full landscape**: Every layer with the vendors that matter in it today.
- **AWS stack**: The same seven layers built on AWS services.
- **Open stack**: The same seven layers built from open source and open weights.

## 01 · Data

**Where the business actually lives.**

The systems of record that run the company and the lake or warehouse that gathers what they know. Every answer an agent gives is only as good as what sits here, so this is the ground the rest of the stack stands on.

### Systems of record

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Salesforce](https://www.salesforce.com) | Salesforce | Customers, deals and service cases: the CRM most enterprises run on. | Full landscape, AWS stack, Open stack |
| [SAP](https://www.sap.com) | SAP | Finance, supply chain and manufacturing: the ERP at the core of large companies. | Full landscape, AWS stack, Open stack |
| [Workday](https://www.workday.com) | Workday | People, payroll and finance. | Full landscape, AWS stack, Open stack |
| [ServiceNow](https://www.servicenow.com) | ServiceNow | IT and employee service: tickets, assets, approvals and workflows. | Full landscape, AWS stack, Open stack |
| [Oracle](https://www.oracle.com) | Oracle | Databases and the Fusion applications for finance, HR and supply chain. | Full landscape, AWS stack |
| [NetSuite](https://www.netsuite.com) | Oracle | Cloud ERP for mid-size companies. | Full landscape |
| [Microsoft 365](https://www.microsoft.com/microsoft-365) | Microsoft | Mail, documents, Teams and SharePoint: where most of the unstructured knowledge sits. | Full landscape, AWS stack, Open stack |
| [Google Workspace](https://workspace.google.com) | Google | Mail, Docs, Sheets and Drive. | Full landscape |
| [Slack](https://slack.com) | Salesforce | Where the work is talked about, and where many agents are asked for help. | Full landscape |
| [Atlassian](https://www.atlassian.com) | Atlassian | Jira and Confluence: the record of what engineering is doing and why. | Full landscape |
| [HubSpot](https://www.hubspot.com) | HubSpot | Marketing, sales and service CRM. | Full landscape |
| [Zendesk](https://www.zendesk.com) | Zendesk | Customer support tickets and conversations. | Full landscape |

### Data lake & warehouse

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Snowflake](https://www.snowflake.com) | Snowflake | The cloud data platform: warehouse, lake and the governed home of the company's numbers. | Full landscape, AWS stack |
| [Databricks](https://www.databricks.com) | Databricks | The lakehouse: data engineering, analytics and machine learning on one platform. | Full landscape, AWS stack |
| [BigQuery](https://cloud.google.com/bigquery) | Google Cloud | Google's serverless data warehouse. | Full landscape |
| [Microsoft Fabric](https://www.microsoft.com/microsoft-fabric) | Microsoft | Microsoft's data platform: OneLake, warehouse and analytics in one service. | Full landscape |
| [Amazon S3](https://aws.amazon.com/s3/) | AWS | Object storage: the data lake under most of the cloud. | Full landscape, AWS stack |
| [S3 Tables](https://aws.amazon.com/s3/features/tables/) | AWS | Managed Apache Iceberg tables stored in S3. | AWS stack |
| [Amazon Redshift](https://aws.amazon.com/redshift/) | AWS | The AWS data warehouse. | AWS stack |
| [Amazon Aurora](https://aws.amazon.com/rds/aurora/) | AWS | Managed PostgreSQL and MySQL for the applications themselves. | AWS stack |
| [Apache Iceberg](https://iceberg.apache.org) | Apache Software Foundation | The open table format that lets any engine read the same lake. | Full landscape, AWS stack, Open stack |
| [PostgreSQL](https://www.postgresql.org) | PostgreSQL Global Development Group | The open source database behind a large share of business applications. | Full landscape, Open stack |
| [MongoDB](https://www.mongodb.com) | MongoDB | The document database. | Full landscape |
| [ClickHouse](https://clickhouse.com) | ClickHouse | Open source column store for fast analytics. | Open stack |
| [DuckDB](https://duckdb.org) | DuckDB Foundation | An analytics database that runs inside your own process. | Open stack |
| [Trino](https://trino.io) | Trino Software Foundation | Open source SQL engine that queries the lake and other stores in place. | Open stack |
| [MinIO](https://www.min.io) | MinIO | S3-compatible object storage you host yourself. | Open stack |

## 02 · Integration & ETL

**How data and actions move between systems.**

Two jobs side by side. Integration connects applications and carries out actions in them as they happen. ETL and pipelines move data in bulk into the lake and keep it fresh. Agents need both: one to act, one to know.

### Integration

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Boomi](https://boomi.com/platform/) | Boomi | Integration platform: connects applications, APIs and data, and now agents. | Full landscape, AWS stack |
| [Workato](https://www.workato.com) | Workato | Integration and automation platform with recipes across thousands of applications. | Full landscape |
| [n8n](https://n8n.io) | n8n | Workflow automation you can host yourself, with source you can read. | Full landscape, Open stack |
| [Make](https://www.make.com) | Make (Celonis) | Visual automation across applications, formerly Integromat. | Full landscape |
| [MuleSoft](https://www.mulesoft.com) | Salesforce | API-led integration and API management. | Full landscape |
| [Zapier](https://zapier.com) | Zapier | Automation between thousands of SaaS applications. | Full landscape |
| [SnapLogic](https://www.snaplogic.com) | SnapLogic | Integration platform for applications and data. | Full landscape |
| [Amazon EventBridge](https://aws.amazon.com/eventbridge/) | AWS | The event bus that connects AWS services and SaaS applications. | AWS stack |
| [AWS Step Functions](https://aws.amazon.com/step-functions/) | AWS | Workflows that orchestrate services step by step. | AWS stack |
| [Amazon AppFlow](https://aws.amazon.com/appflow/) | AWS | Managed data flows between SaaS applications and AWS. | AWS stack |
| [Amazon API Gateway](https://aws.amazon.com/api-gateway/) | AWS | Publishes and protects the APIs that systems and agents call. | AWS stack |
| [Apache Camel](https://camel.apache.org) | Apache Software Foundation | Open source integration framework with hundreds of connectors. | Open stack |
| [Temporal](https://temporal.io) | Temporal Technologies | Open source durable workflows: long-running steps that survive failure. | Open stack |

### ETL & pipelines

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Apache Airflow](https://airflow.apache.org) | Apache Software Foundation | The open source scheduler most data pipelines run on. | Full landscape, Open stack |
| [Boomi Data Integration](https://boomi.com/platform/boomi-data-integration/) | Boomi | ELT, change data capture and reverse ETL on the Boomi platform. | Full landscape, AWS stack |
| [dbt](https://www.getdbt.com) | dbt Labs | Transformations written as SQL models, tested and versioned like code. | Full landscape, Open stack |
| [Fivetran](https://www.fivetran.com) | Fivetran | Managed connectors that load SaaS and database data into the warehouse. | Full landscape |
| [Airbyte](https://airbyte.com) | Airbyte | Open source connectors for moving data into the lake. | Full landscape, Open stack |
| [Informatica](https://www.informatica.com) | Informatica | Enterprise data integration, quality and governance. | Full landscape |
| [Apache Kafka](https://kafka.apache.org) | Apache Software Foundation | The event log that streams what happens, as it happens. | Full landscape, Open stack |
| [AWS Glue](https://aws.amazon.com/glue/) | AWS | Serverless ETL and the data catalog on AWS. | AWS stack |
| [Amazon MWAA](https://aws.amazon.com/managed-workflows-for-apache-airflow/) | AWS | Managed Workflows for Apache Airflow: Airflow run by AWS. | AWS stack |
| [Amazon MSK](https://aws.amazon.com/msk/) | AWS | Managed Apache Kafka on AWS. | AWS stack |
| [Dagster](https://dagster.io) | Dagster Labs | Open source orchestrator built around data assets. | Open stack |
| [Apache Spark](https://spark.apache.org) | Apache Software Foundation | The open source engine for large-scale data processing. | Open stack |

## 03 · Semantic & context layer

**What the data means, in words an agent can use.**

Raw tables do not tell an agent what 'revenue' or 'at risk' means. This layer does: MCP servers that expose data and actions as tools, semantic models that hold one governed definition of every metric, and retrieval that finds the right documents and memories. It sits under the trust layer, which decides who may use it.

### MCP servers

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Model Context Protocol](https://modelcontextprotocol.io) | Agentic AI Foundation | The open protocol that lets any agent use any system's tools and data. | Full landscape, AWS stack, Open stack |
| [Snowflake MCP server](https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-agents-mcp) | Snowflake | Snowflake's managed MCP server: Cortex Agents, Analyst, Search and SQL as tools, inside your account. | Full landscape, AWS stack |
| [Databricks MCP](https://docs.databricks.com/aws/en/generative-ai/mcp/managed-mcp) | Databricks | Managed MCP endpoints over the data and tools governed in Unity Catalog. | Full landscape |
| [dbt MCP server](https://docs.getdbt.com/docs/dbt-ai/about-mcp) | dbt Labs | Exposes dbt models and governed metrics to agents. | Full landscape, Open stack |
| [Make MCP Server](https://www.make.com/en/mcp) | Make (Celonis) | Turns Make scenarios into tools an agent can call. | Full landscape |
| [Zapier MCP](https://docs.zapier.com/mcp/home) | Zapier | Thousands of application actions offered to agents over MCP. | Full landscape |
| [n8n MCP](https://docs.n8n.io/advanced-ai/mcp/accessing-n8n-mcp-server/) | n8n | n8n workflows served as MCP tools, and MCP tools used inside workflows. | Open stack |

### Semantic layer

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Snowflake Semantic Views](https://docs.snowflake.com/en/user-guide/views-semantic/overview) | Snowflake | Metrics, dimensions and their business meaning defined once, in the warehouse. | Full landscape, AWS stack |
| [AWS Context](https://www.aboutamazon.com/news/aws/aws-re-invent-2026-ai-news-updates) | AWS | A graph of the company's data, business terms, metrics and rules that agents reach over MCP. | Full landscape, AWS stack |
| [Unity Catalog metric views](https://docs.databricks.com/aws/en/uc-semantics/metric-views/) | Databricks | Governed metric definitions in the Databricks catalog. | Full landscape |
| [dbt Semantic Layer](https://www.getdbt.com/product/semantic-layer) | dbt Labs | Metrics defined in code with MetricFlow and served to every tool the same way. | Full landscape, Open stack |
| [Cube](https://cube.dev) | Cube Dev | A semantic layer between the warehouse and every consumer, people or agents. | Full landscape, Open stack |
| [AtScale](https://www.atscale.com) | AtScale | Enterprise semantic layer with its own MCP server. | Full landscape |
| [Apache Ossie](https://ossie.apache.org) | Apache Software Foundation (incubating) | An open specification for exchanging semantic models, formerly Open Semantic Interchange. | Full landscape, Open stack |

### Retrieval & memory

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Pinecone](https://www.pinecone.io) | Pinecone | Managed vector database for retrieval. | Full landscape |
| [Weaviate](https://weaviate.io) | Weaviate | Open source vector database. | Full landscape, Open stack |
| [Elasticsearch](https://www.elastic.co) | Elastic | Search across text and vectors. | Full landscape |
| [Neo4j](https://neo4j.com) | Neo4j | The graph database behind many knowledge graphs and GraphRAG. | Full landscape, Open stack |
| [Bedrock Knowledge Bases](https://aws.amazon.com/bedrock/knowledge-bases/) | AWS | Managed retrieval over your documents for models on Bedrock. | AWS stack |
| [Amazon S3 Vectors](https://aws.amazon.com/s3/features/vectors/) | AWS | Vector storage built into S3. | AWS stack |
| [AgentCore Memory](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html) | AWS | Short- and long-term memory for agents. | AWS stack |
| [OpenSearch](https://opensearch.org) | OpenSearch Software Foundation | Open source search and vector engine, also offered as a managed AWS service. | AWS stack, Open stack |
| [pgvector](https://github.com/pgvector/pgvector) | Open source | Vector search inside PostgreSQL. | Open stack |
| [Qdrant](https://qdrant.tech) | Qdrant | Open source vector database. | Open stack |
| [LlamaIndex](https://www.llamaindex.ai) | LlamaIndex | Open source framework for connecting models to your documents. | Open stack |

## 04 · Trust layer

**Every call is identified, checked, routed and logged.**

The control point of the whole stack. AI gateways and model routers sit between agents and models. MCP gateways sit between agents and tools. Identity, policy and guardrails decide what an agent may do, and observability keeps the record. Nothing above reaches anything below without passing through here.

### AI gateways & model routers

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Cloudflare AI Gateway](https://developers.cloudflare.com/ai-gateway/) | Cloudflare | One endpoint in front of every model provider: caching, rate limits, fallbacks and logs. | Full landscape |
| [Kong AI Gateway](https://konghq.com/products/kong-ai-gateway) | Kong | API gateway extended to govern model and MCP traffic. | Full landscape, Open stack |
| [Boomi AI Gateway](https://boomi.com/platform/ai-gateway/) | Boomi | Control over AI and MCP traffic on the Boomi platform. | Full landscape, AWS stack |
| [Portkey](https://portkey.ai) | Palo Alto Networks | AI gateway with routing, guardrails and cost controls. | Full landscape |
| [LiteLLM](https://www.litellm.ai) | BerriAI | Open source proxy that speaks one API to every model provider. | Full landscape, Open stack |
| [OpenRouter](https://openrouter.ai) | OpenRouter | A marketplace and router across hundreds of models. | Full landscape |
| [Vercel AI Gateway](https://vercel.com/ai-gateway) | Vercel | One key and one bill across model providers, with failover. | Full landscape |
| [Apigee](https://cloud.google.com/apigee) | Google Cloud | Google's API management, used as an AI gateway. | Full landscape |
| [Azure API Management](https://azure.microsoft.com/products/api-management) | Microsoft | Microsoft's API gateway with AI gateway policies. | Full landscape |
| [Not Diamond](https://www.notdiamond.ai) | Not Diamond | A model router that picks the best model for each prompt. | Full landscape |
| [Amazon Bedrock Gateway](https://aws.amazon.com/bedrock/) | AWS | Central model access, spend limits and task-based routing on Bedrock. | AWS stack |
| [Agent Router](https://theagentrouter.ai) | Agentic AI Foundation | Open source AI gateway built on Envoy, formerly Envoy AI Gateway. | Open stack |

### MCP gateways & registries

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Cloudflare MCP portals](https://developers.cloudflare.com/cloudflare-one/access-controls/ai-controls/mcp-portals/) | Cloudflare | One governed front door to a company's MCP servers. | Full landscape |
| [Boomi Connect](https://boomi.com/platform/connect/) | Boomi | Boomi's managed MCP gateway, with a registry of approved MCP servers. | Full landscape, AWS stack |
| [Workato Enterprise MCP](https://www.workato.com/agentic) | Workato | Governed MCP servers built from Workato's connectors. | Full landscape |
| [MuleSoft Agent Fabric](https://www.mulesoft.com/ai/agent-fabric) | Salesforce | Registry, broker and governance for agents and MCP servers. | Full landscape |
| [Docker MCP Gateway](https://docs.docker.com/ai/mcp-catalog-and-toolkit/mcp-gateway/) | Docker | Runs MCP servers in containers behind one gateway. | Full landscape, Open stack |
| [AgentCore Gateway](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html) | AWS | Turns APIs and Lambda functions into MCP tools and fronts existing MCP servers. | Full landscape, AWS stack |
| [AgentCore Registry](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html) | AWS | The catalogue of approved agents, MCP servers, tools and skills. | AWS stack |
| [ContextForge](https://github.com/IBM/mcp-context-forge) | IBM (open source) | Open source MCP gateway and registry. | Open stack |

### Identity, policy & guardrails

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Okta](https://www.okta.com) | Okta | Identity for people, and now for the agents acting for them. | Full landscape |
| [Microsoft Entra](https://www.microsoft.com/security/business/microsoft-entra) | Microsoft | Microsoft's identity platform, with identities for agents. | Full landscape |
| [AWS Greenlight](https://aws.amazon.com/greenlight/) | AWS | Turns business rules written in plain language into checks an agent's tool calls cannot bypass. | Full landscape, AWS stack |
| [Prisma AIRS](https://www.paloaltonetworks.com/prisma/prisma-ai-runtime-security) | Palo Alto Networks | Security for AI applications, models and agents. | Full landscape |
| [AWS IAM for agents](https://aws.amazon.com/iam/) | AWS | Verifiable identities and scoped credentials for agents. | AWS stack |
| [AgentCore Policy](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html) | AWS | Deterministic rules on which tools an agent may call, and how. | AWS stack |
| [Bedrock Guardrails](https://aws.amazon.com/bedrock/guardrails/) | AWS | Content filters, PII masking and grounding checks around model calls. | AWS stack |
| [Keycloak](https://www.keycloak.org) | CNCF | Open source identity and access management. | Open stack |
| [Open Policy Agent](https://www.openpolicyagent.org) | CNCF | Open source policy engine: rules as code, checked on every request. | Open stack |
| [NeMo Guardrails](https://github.com/NVIDIA/NeMo-Guardrails) | NVIDIA (open source) | Open source guardrails for what a model may say and do. | Open stack |

### Observability & evals

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Langfuse](https://langfuse.com) | Langfuse | Open source tracing, evaluation and prompt management for LLM applications. | Full landscape, Open stack |
| [LangSmith](https://www.langchain.com/langsmith) | LangChain | Tracing and evaluation for agents. | Full landscape |
| [Datadog](https://www.datadoghq.com) | Datadog | Monitoring for the whole estate, including LLM calls and agents. | Full landscape |
| [Weights & Biases](https://wandb.ai) | CoreWeave | Experiment tracking, evaluations and traces. | Full landscape |
| [AgentCore Observability](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html) | AWS | Traces and monitoring for agents, over OpenTelemetry. | AWS stack |
| [OpenTelemetry](https://opentelemetry.io) | CNCF | The open standard for traces, metrics and logs. | Open stack |

## 05 · Models & hosting

**Where models are served, tuned and routed to, and where apps run.**

The machinery. Cloud model platforms serve the frontier models under your own account. Inference and fine-tuning services run open models fast and tune them on your data. App hosting is where the applications and agents you build actually live.

### Model platforms

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Amazon Bedrock](https://aws.amazon.com/bedrock/) | AWS | Managed access to foundation models from many labs, inside AWS. | Full landscape, AWS stack |
| [Amazon SageMaker AI](https://aws.amazon.com/sagemaker/) | AWS | Build, train, fine-tune and deploy your own models. | Full landscape, AWS stack |
| [Microsoft Foundry](https://azure.microsoft.com/products/ai-foundry) | Microsoft | Models, tools and agent services on Azure. | Full landscape |
| [Google Cloud AI](https://cloud.google.com/gemini-enterprise) | Google Cloud | Gemini and partner models on Google Cloud's enterprise AI platform. | Full landscape |
| [NVIDIA](https://www.nvidia.com/ai/) | NVIDIA | The chips underneath, plus NIM services for running models anywhere. | Full landscape |
| [Hugging Face](https://huggingface.co) | Hugging Face | The hub for open models and datasets, with endpoints to run them. | Full landscape, Open stack |

### Inference & fine-tuning as a service

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Fireworks AI](https://fireworks.ai) | Fireworks AI | Fast inference and fine-tuning for open models. | Full landscape |
| [Together AI](https://www.together.ai) | Together AI | Inference, fine-tuning and GPU clusters for open models. | Full landscape |
| [Baseten](https://www.baseten.co) | Baseten | Production inference for your own and open models. | Full landscape |
| [Modal](https://modal.com) | Modal | Serverless GPUs for inference, training and batch jobs. | Full landscape |
| [Replicate](https://replicate.com) | Cloudflare | Run and fine-tune open models with one API call. | Full landscape |
| [Groq](https://groq.com) | Groq | Very fast inference on its own chips. | Full landscape |
| [Cerebras](https://www.cerebras.ai) | Cerebras | Very fast inference on wafer-scale chips. | Full landscape |
| [Runpod](https://www.runpod.io) | Runpod | GPU pods and serverless endpoints for training and inference. | Full landscape |
| [DeepInfra](https://deepinfra.com) | DeepInfra | Low-cost inference for open models. | Full landscape |
| [CoreWeave](https://www.coreweave.com) | CoreWeave | GPU cloud, with a service for fine-tuning. | Full landscape |
| [vLLM](https://docs.vllm.ai) | Open source | The open source engine most teams use to serve open models themselves. | Open stack |
| [Ollama](https://ollama.com) | Ollama | Run open models on your own machine. | Open stack |
| [Unsloth](https://unsloth.ai) | Unsloth AI | Open source fine-tuning that runs on modest hardware. | Open stack |

### App hosting

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Vercel](https://vercel.com) | Vercel | Hosting for web applications and the agents behind them. | Full landscape |
| [Cloudflare Workers](https://workers.cloudflare.com) | Cloudflare | Code, agents and MCP servers run at the edge. | Full landscape |
| [Netlify](https://www.netlify.com) | Netlify | Hosting for web applications. | Full landscape |
| [Fly.io](https://fly.io) | Fly.io | Run containers close to users, including sandboxes for agents. | Full landscape |
| [Render](https://render.com) | Render | Managed services, databases and background jobs. | Full landscape |
| [Railway](https://railway.com) | Railway | Deploy services and databases from a repository. | Full landscape |
| [Supabase](https://supabase.com) | Supabase | Postgres, auth and storage as a backend. | Full landscape |
| [Replit](https://replit.com) | Replit | Build and host applications by describing them. | Full landscape |
| [Lovable](https://lovable.dev) | Lovable | Build and host applications by chatting. | Full landscape |
| [Google Cloud Run](https://cloud.google.com/run) | Google Cloud | Serverless containers on Google Cloud. | Full landscape |
| [Azure Container Apps](https://azure.microsoft.com/products/container-apps) | Microsoft | Serverless containers on Azure. | Full landscape |
| [AWS Lambda](https://aws.amazon.com/lambda/) | AWS | Functions that run on demand. | AWS stack |
| [AWS Amplify](https://aws.amazon.com/amplify/) | AWS | Hosting for web and mobile applications on AWS. | AWS stack |
| [Amazon EKS](https://aws.amazon.com/eks/) | AWS | Managed Kubernetes on AWS. | AWS stack |
| [Kubernetes](https://kubernetes.io) | CNCF | The open source platform that runs containers anywhere. | Open stack |
| [Docker](https://www.docker.com) | Docker | Containers: the unit everything else ships in. | Open stack |

## 06 · Agent platforms

**Where agents are built, run and managed.**

An agent is a model in a loop with tools, instructions and limits. These are the platforms that give it a runtime, memory and a place in the organisation: the clouds' agent services, the agent builders inside the business applications and integration platforms, and the frameworks developers use to write their own.

### Agent platforms

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Amazon Bedrock AgentCore](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html) | AWS | Build, deploy and operate agents on AWS with any framework and any model. | Full landscape, AWS stack |
| [AWS Quick](https://aws.amazon.com/blogs/machine-learning/your-complete-guide-to-aws-quick-at-aws-reinvent-2026/) | AWS | The agent suite for everyday work, formerly Amazon Quick Suite: build agents and apps by asking. | Full landscape, AWS stack |
| [Claude Managed Agents](https://www.aboutamazon.com/news/aws/aws-re-invent-2026-ai-news-updates) | Anthropic and AWS | Long-running Claude agents hosted for you, also inside Amazon Bedrock. | Full landscape, AWS stack |
| [Gemini Enterprise](https://cloud.google.com/gemini-enterprise) | Google Cloud | Google's agent platform for the whole company. | Full landscape |
| [Microsoft 365 Copilot](https://www.microsoft.com/microsoft-365/copilot) | Microsoft | Agents inside Microsoft 365, and the tools to build your own. | Full landscape |
| [Agentforce](https://www.salesforce.com/agentforce/) | Salesforce | Agents built on Salesforce data and actions. | Full landscape |
| [ServiceNow AI Agents](https://www.servicenow.com/products/ai-agents.html) | ServiceNow | Agents inside ServiceNow workflows. | Full landscape |
| [Snowflake Cortex Agents](https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-agents) | Snowflake | Agents that plan and answer over data governed in Snowflake. | Full landscape |
| [Agent Bricks](https://www.databricks.com/product/artificial-intelligence/agent-bricks) | Databricks | Agents built and evaluated on your Databricks data. | Full landscape |

### Integration-native agents

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Boomi Agentstudio](https://boomi.com/platform/agentstudio/) | Boomi | Design agents, register them and govern them with Agent Control Tower, on top of every Boomi integration. | Full landscape, AWS stack |
| [Workato Agent Studio](https://www.workato.com/agentic) | Workato | Build agents, or start from prebuilt Genies, over Workato's connectors. | Full landscape |
| [n8n AI agents](https://n8n.io/ai-agents/) | n8n | Agents as nodes inside n8n workflows. | Full landscape, Open stack |
| [Make AI Agents](https://www.make.com/en/ai-agents) | Make (Celonis) | Agents that use Make scenarios as their tools. | Full landscape |

### Agent frameworks

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Claude Agent SDK](https://platform.claude.com/docs/en/agent-sdk/overview) | Anthropic | The loop behind Claude Code as a library for your own agents. | Full landscape |
| [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/) | OpenAI | OpenAI's open source framework for agents and handoffs. | Full landscape, Open stack |
| [Agent Development Kit](https://google.github.io/adk-docs/) | Google | Google's open source framework for building agents. | Full landscape, Open stack |
| [Strands Agents](https://strandsagents.com) | AWS (open source) | AWS's open source agent SDK. | Full landscape, AWS stack, Open stack |
| [LangGraph](https://www.langchain.com/langgraph) | LangChain | Open source runtime for stateful agents. | Full landscape, Open stack |
| [CrewAI](https://www.crewai.com) | CrewAI | Open source framework for teams of agents. | Full landscape, Open stack |
| [Microsoft Agent Framework](https://github.com/microsoft/agent-framework) | Microsoft (open source) | The successor to AutoGen and Semantic Kernel. | Full landscape, Open stack |
| [Pydantic AI](https://ai.pydantic.dev) | Pydantic | Typed agents in Python. | Open stack |
| [Mastra](https://mastra.ai) | Mastra | Agents and workflows in TypeScript. | Open stack |
| [Dify](https://dify.ai) | LangGenius | Open source platform for building agents and workflows visually. | Open stack |

## 07 · Frontier labs & harnesses

**The models, and the harnesses people and agents work in.**

The top of the stack and the part that changes fastest. The labs make the models. The harness is what turns a model into something that works: the loop, the tools, the files and the permissions. Each lab ships its own, and open harnesses run any model you point them at.

### Labs & their models

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Anthropic](https://www.anthropic.com) | Anthropic | The lab behind Claude. | Full landscape, AWS stack |
| [Claude](https://claude.com) | Anthropic | Anthropic's models: the Fable, Opus, Sonnet and Haiku families. | Full landscape, AWS stack |
| [OpenAI](https://openai.com) | OpenAI | The lab behind ChatGPT and the GPT models. | Full landscape |
| [Google DeepMind](https://deepmind.google) | Google | Google's AI lab. | Full landscape |
| [Gemini](https://gemini.google.com) | Google | Google's models, across its apps and cloud. | Full landscape |
| [Grok](https://grok.com) | xAI | xAI's models and assistant. | Full landscape |
| [Meta](https://ai.meta.com) | Meta | Meta's lab: its own assistant models, and the open-weight Llama line. | Full landscape, Open stack |
| [Mistral](https://mistral.ai) | Mistral AI | The European lab, with open-weight and commercial models. | Full landscape, Open stack |
| [Amazon Ergo](https://www.aboutamazon.com/news/aws/aws-re-invent-2026-ai-news-updates) | Amazon | Amazon's open-weights model for software engineering and agents. | AWS stack, Open stack |
| [Amazon Nova](https://aws.amazon.com/nova/) | Amazon | Amazon's own model family on Bedrock. | AWS stack |
| [Cohere](https://cohere.com) | Cohere | Models and an agent platform built for enterprises. | Full landscape |
| [DeepSeek](https://www.deepseek.com) | DeepSeek | Open-weight models with strong reasoning. | Full landscape, Open stack |
| [Qwen](https://qwen.ai) | Alibaba | Alibaba's open-weight model family. | Full landscape, Open stack |
| [Gemma](https://ai.google.dev/gemma) | Google | Google's open-weight models. | Open stack |

### Their harnesses

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [Claude Code](https://claude.com/product/claude-code) | Anthropic | Anthropic's coding agent: terminal, IDE, desktop and web. | Full landscape, AWS stack |
| [Claude Cowork](https://claude.com/product/cowork) | Anthropic | The same agent loop for knowledge work: files, documents and connected applications. | Full landscape |
| [ChatGPT Work](https://chatgpt.com) | OpenAI | ChatGPT as a work agent across a company's applications. | Full landscape |
| [Codex](https://openai.com/codex/) | OpenAI | OpenAI's coding agent: CLI, IDE and cloud. | Full landscape |
| [OpenAI Dots](https://openai.com) | OpenAI | Always-on agent coworkers, each with its own cloud computer. | Full landscape |
| [Gemini CLI](https://github.com/google-gemini/gemini-cli) | Google | Google's terminal agent. | Full landscape |
| [Antigravity](https://antigravity.google) | Google | Google's agent-first development platform. | Full landscape |
| [Grok Build](https://grok.com) | xAI | xAI's coding harness: a desktop app and a terminal agent. | Full landscape |
| [Grok Bot](https://docs.grok.com/grok-bot/teams-and-enterprises) | xAI | AI teammates that work in Slack and Teams. | Full landscape |
| [Mistral Vibe](https://mistral.ai) | Mistral AI | Mistral's assistant and coding agent. | Full landscape |
| [Kiro](https://kiro.dev) | AWS | AWS's agentic IDE and CLI, built around specs. | Full landscape, AWS stack |

### Open harnesses

| Product | From | What it does | In |
| --- | --- | --- | --- |
| [OpenCode](https://github.com/anomalyco/opencode) | Anomaly | Open source terminal coding agent for any model. | Full landscape, Open stack |
| [Goose](https://github.com/block/goose) | Agentic AI Foundation | Open source agent runtime, started at Block. | Full landscape, Open stack |
| [Cline](https://cline.bot) | Cline | Open source coding agent for the IDE and the terminal. | Full landscape, Open stack |
| [OpenHands](https://www.openhands.dev) | All Hands AI | Open source autonomous coding agent. | Full landscape, Open stack |
| [pi](https://github.com/earendil-works/pi) | Earendil | A minimal open source terminal coding agent. | Full landscape, Open stack |
| [OpenClaw](https://github.com/openclaw/openclaw) | OpenClaw Foundation | Open source personal agent that runs on your own machine. | Full landscape, Open stack |
| [Hermes Agent](https://github.com/NousResearch/hermes-agent) | Nous Research | Open source personal agent that improves its own skills. | Full landscape, Open stack |

## One request, traced through the stack

1. **Someone asks a question** (Frontier labs & harnesses). In the harness they already work in, a sales lead asks: which customers are at risk this quarter?
2. **An agent takes the job** (Agent platforms). An agent built for account health picks it up, with its own instructions, tools and limits.
3. **The AI gateway checks the call** (Trust layer). Before any model sees it, the gateway knows who is asking, applies policy and budget, picks a model and logs the call.
4. **A model does the thinking** (Models & hosting). The model reads the question, sees it needs facts it does not have, and asks for a tool.
5. **The MCP gateway opens only the right tools** (Trust layer). The agent reaches just the tools this person is allowed to use. Everything else stays closed.
6. **The semantic layer says what 'at risk' means** (Semantic & context layer). One governed definition of the metric, so the agent does not invent its own SQL or its own meaning.
7. **Integration fetches what is live** (Integration & ETL). Open support cases and renewal dates come straight from the systems that own them, through connectors already in place.
8. **The data answers** (Data). The warehouse returns the rows. The systems of record stay the source of truth.
9. **Checked on the way back** (Trust layer). Sensitive fields are masked, the answer is checked against the rules, and the whole path is on record.
10. **The answer, with its receipts** (Frontier labs & harnesses). The sales lead gets the at-risk list in plain words, and can see where every number came from.
