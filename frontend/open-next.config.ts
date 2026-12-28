// Configuração do adaptador OpenNext para publicar o Next.js no Cloudflare Workers.
// Sem cache incremental em R2: as telas buscam os dados no navegador, e o R2 exige
// cadastrar cartão no Cloudflare (o objetivo é ficar no plano gratuito).
import { defineCloudflareConfig } from "@opennextjs/cloudflare";

export default defineCloudflareConfig({});
