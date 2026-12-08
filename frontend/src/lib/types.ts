/** SAD Carcinicultura — Tipos TypeScript compartilhados. */

// ── Enums ─────────────────────────────────────────────
export type RoleUsuario = "CAMPO" | "VIGIA" | "GESTOR";
export type StatusCiclo = "PLANEJADO" | "ATIVO" | "PAUSADO" | "FINALIZADO" | "CANCELADO";
export type NivelSobraBandeja = "SEM_SOBRA" | "SOBRA_LEVE" | "SOBRA_MODERADA" | "SOBRA_EXCESSIVA";
export type StatusAlimentar = "NORMAL" | "SUB_ARRAC_SUSPEITO" | "SUPER_ARRAC_SUSPEITO";

// Vivos pela contagem de mortos x vivos pela alimentação
export type SituacaoConfronto = "DE_ACORDO" | "PERDA_NAO_CONTADA" | "MORTOS_ACIMA_DO_CONSUMO" | "SEM_DADOS";

export interface ConfrontoVivos {
  mortos_acumulados: number;
  sobrevivencia_por_mortos_pct: number;
  sobrevivencia_por_consumo_pct: number | null;
  sobrevivencia_estimada_pct: number;
  situacao: SituacaoConfronto;
}
export type CategoriaCusto = "RACAO" | "ENERGIA_ELETRICA" | "MAO_DE_OBRA" | "POS_LARVAS" | "PROBIOTICOS_QUIMICOS" | "MANUTENCAO" | "OUTROS";
export type FaseCusto = "PREPARO" | "CULTIVO" | "DESPESCA";
export type RecomendacaoDespesca = "MANTER_CULTIVO" | "DESPESCA_IMEDIATA";
export type ComportamentoCamarao = "NORMAL_FUNDO" | "FLOR_DAGUA_BOQUEANDO" | "NATACAO_AGITADA" | "ECDISE_MASSIVA" | "PRESENCA_BORDAS";
export type StatusEnergia = "REDE_CONCESSIONARIA" | "GERADOR_DIESEL" | "SEM_ENERGIA_QUEDA";
export type ClassificacaoOxigenio = "NORMAL" | "ALERTA" | "EMERGENCIA";

// ── Auth ──────────────────────────────────────────────
export interface TokenResponse {
  access_token: string;
  token_type: string;
  role: RoleUsuario;
  nome: string;
  email?: string | null;
  is_superadmin?: boolean;
}

export interface Usuario {
  id: string;
  nome_completo: string;
  email: string;
  papel: RoleUsuario;
  telefone_emergencia: string | null;
  ativo: boolean;
  created_at: string;
  is_superadmin?: boolean;
}

// ── Viveiro ───────────────────────────────────────────
export interface Viveiro {
  id: string;
  identificacao: string;
  area_util_m2: number;
  profundidade_media_m: number | null;
  localizacao: string | null;
  status_ativo: boolean;
  created_at: string;
  updated_at: string;
}

// ── Ciclo Produtivo ───────────────────────────────────
export interface CicloProdutivo {
  id: string;
  viveiro_id: string;
  // Data prevista enquanto PLANEJADO; passa a ser a real ao povoar
  data_povoamento: string;
  // Vazios no ciclo PLANEJADO (antes do povoamento)
  quantidade_pos_larvas: number | null;
  custo_aquisicao_pl: number | null;
  peso_medio_pl_g?: number | null;
  laboratorio_origem: string | null;
  status: StatusCiclo;
  tabela_alimentar_id?: string | null;
  data_despesca_real: string | null;
  biomassa_colhida_kg: number | null;
  receita_real_rs: number | null;
  created_at: string;
}

export interface MetricasAtuais {
  ciclo_id: string;
  viveiro_identificacao: string;
  dias_cultivo: number;
  densidade_estocagem: number;
  // População atual (já descontadas as vendas) ÷ área
  densidade_atual?: number | null;
  alerta_hiperdensidade: boolean;
  populacao_inicial: number;
  taxa_sobrevivencia_fuzzy_pct: number;
  confronto_vivos?: ConfrontoVivos | null;
  populacao_estimada: number;
  peso_medio_atual_g: number | null;
  biomassa_atual_kg: number | null;
  racao_acumulada_kg: number;
  fca_atual: number | null;
  classificacao_fca: string | null;
  taxa_alimentar_clifford_pct: number | null;
  racao_diaria_sugerida_kg: number | null;
  custo_operacional_total_rs: number | null;
  receita_bruta_estimada_rs: number | null;
  // Lucro estimado se despescar hoje: já inclui a receita das vendas anteriores
  lucro_operacional_rs: number | null;
  margem_operacional_pct: number | null;
  preco_venda_atual_rs_kg: number | null;
  // Só o GESTOR recebe: soma das vendas e (receita realizada − custo total lançado)
  receita_realizada_rs?: number | null;
  lucro_realizado_rs?: number | null;
  entradas_faltantes?: string[];
}

// ── Etapas do preparo (ciclo PLANEJADO) ───────────────
export type TipoEtapa = "SECAGEM" | "CALAGEM" | "ADUBACAO" | "ABASTECIMENTO" | "TRATAMENTO_AGUA" | "OUTRA";
export type StatusEtapa = "PENDENTE" | "EM_ANDAMENTO" | "CONCLUIDA" | "NAO_REALIZADA";

export interface EtapaPreparo {
  id: string;
  ciclo_id: string;
  tipo: TipoEtapa;
  status: StatusEtapa;
  data_inicio: string | null;
  data_fim: string | null;
  observacao: string | null;
  ordem: number;
}

// ── Biometria ─────────────────────────────────────────
export interface Biometria {
  id: string;
  ciclo_id: string;
  data_medicao: string;
  quantidade_amostrada: number;
  peso_total_amostra_g: number | null;
  peso_medio_g: number;
  ganho_medio_semanal_g: number | null;
  uniformidade_percentual: number | null;
  observacoes: string | null;
  responsavel_id?: string | null;
  responsavel_nome?: string | null;
  created_at: string;
}

// ── Manejo Alimentar ──────────────────────────────────
export interface ManejoAlimentar {
  id: string;
  ciclo_id: string;
  data_registro: string;
  quantidade_racao_kg: number;
  taxa_alimentar_calculada_pct: number | null;
  sobra_bandeja_nivel: NivelSobraBandeja;
  status_alimentar_ajustado: StatusAlimentar | null;
  taxa_sobrevivencia_estimada_fuzzy: number | null;
  camaroes_mortos?: number | null;
  created_at: string;
}

export interface RecomendacaoAlimentar {
  racao_diaria_sugerida_kg: number;
  taxa_clifford_pct: number;
  biomassa_estimada_kg: number;
  ajuste_sugerido: string;
  // Confronto do dia: ração lançada hoje contra a ração da tabela alimentar
  racao_tabela_dia_kg?: number | null;
  racao_lancada_hoje_kg?: number | null;
  consumo_vs_tabela_pct?: number | null;
  status_alimentar?: StatusAlimentar | null;
  confronto_vivos?: ConfrontoVivos | null;
}

// ── Simulação de Despesca ─────────────────────────────
export interface SimulacaoResponse {
  ciclo_id: string;
  data_referencia: string;
  peso_medio_atual_g: number;
  biomassa_atual_kg: number;
  lucro_operacional_atual_rs: number;
  dias_horizonte: number;
  peso_medio_projetado_g: number;
  biomassa_projetada_kg: number;
  receita_projetada_rs: number;
  custo_adicional_projetado_rs: number;
  lucro_projetado_rs: number;
  delta_v_rs: number;
  recomendacao: RecomendacaoDespesca;
  justificativa: string;
  simulacao_id?: string | null;
  preco_atual_rs_kg: number;
  preco_futuro_rs_kg: number;
  custo_diario_rs: number;
  premissas: string[];
}

export interface SimulacaoComparativa {
  simulacoes: SimulacaoResponse[];
  melhor_cenario: SimulacaoResponse | null;
  melhor_dia: SimulacaoResponse | null;
}

// ── Ronda Noturna ─────────────────────────────────────
export interface RondaNoturna {
  id: string;
  ciclo_id: string;
  vigia_id: string;
  vigia_nome: string;
  data_hora_ronda: string;
  oxigenio_dissolvido_mg_l: number;
  temperatura_agua_c: number;
  comportamento: ComportamentoCamarao;
  observacoes: string | null;
  classificacao_oxigenio: ClassificacaoOxigenio;
  created_at: string;
  aeradores_instalados: number | null;
  aeradores_ligados: number | null;
  taxa_aeracao_pct: number | null;
  fonte_energia: StatusEnergia | null;
  falha_mecanica_detectada: boolean | null;
  alertas?: Alerta[];
}

// ── Alertas ───────────────────────────────────────────
export type NivelAlerta = "INFO" | "AVISO" | "CRITICO";
export type StatusAlerta = "ABERTO" | "RESOLVIDO";

export interface Alerta {
  id: string;
  ciclo_id: string;
  viveiro_id: string;
  viveiro_identificacao: string | null;
  ronda_id: string | null;
  nivel: NivelAlerta;
  codigo: string;
  titulo: string;
  mensagem: string;
  status: StatusAlerta;
  resolvido_em: string | null;
  observacao_resolucao: string | null;
  created_at: string;
}

// ── Custos ────────────────────────────────────────────
export interface CustoOperacional {
  id: string;
  ciclo_id: string;
  data_lancamento: string;
  categoria: CategoriaCusto;
  descricao: string;
  valor_rs: number;
  fase: FaseCusto;
  created_at: string;
}

export interface CustoResumo {
  categoria: CategoriaCusto;
  total_rs: number;
  qtd_lancamentos: number;
}

// ── Insumos ───────────────────────────────────────────
// A API devolve null no que o papel não pode ver: saldo (VIGIA), preço médio e saldo negativo (CAMPO e VIGIA)
export interface Insumo {
  id: string;
  nome: string;
  unidade_uso: string;
  categoria: CategoriaCusto;
  ativo: boolean;
  saldo: number | null;
  preco_medio_rs: number | null;
  saldo_negativo: boolean | null;
}

export interface CompraInsumo {
  id: string;
  insumo_id: string;
  data_compra: string;
  quantidade: number;
  valor_total_rs: number;
  fornecedor: string | null;
  observacao: string | null;
  retroativo: boolean;
  created_at: string;
  ciclos_encerrados_recalculados?: number; // só na resposta da correção
}

export interface UsoInsumo {
  id: string;
  insumo_id: string;
  insumo_nome: string;
  unidade_uso: string;
  data_uso: string;
  quantidade: number;
  fase: FaseCusto;
  // Etapa do preparo em que o insumo foi usado; o PUT precisa reenviá-la para mantê-la
  etapa_id: string | null;
  retroativo: boolean;
  observacao: string | null;
  // Só o GESTOR recebe os campos de valor
  preco_unitario_rs: number | null;
  valor_rs: number | null;
  pendente_de_valor: boolean | null;
  // Preço fixado pelo gestor (nota fiscal); null = vale o preço médio. O PUT precisa reenviá-lo para mantê-lo
  preco_corrigido_rs: number | null;
  recalculado_em: string | null;
}

// ── Vendas do ciclo (só GESTOR) ───────────────────────
export type TipoVenda = "DESBASTE" | "DESPESCA_FINAL";

export interface VendaCiclo {
  id: string;
  ciclo_id: string;
  data_venda: string;
  tipo: TipoVenda;
  biomassa_kg: number;
  peso_medio_g: number;
  animais_estimados: number;
  preco_kg: number;
  valor_total_rs: number;
  comprador: string | null;
  observacao: string | null;
  retroativo: boolean;
  created_at: string;
}

// ── Financeiro do ciclo (só GESTOR) ───────────────────
export interface CustoFaseCategoria {
  fase: FaseCusto;
  categoria: CategoriaCusto;
  total_rs: number;
}

export interface FinanceiroCiclo {
  custos_por_fase: Record<string, number>;
  custos_por_categoria: Record<string, number>;
  custos_fase_categoria: CustoFaseCategoria[];
  vendas: VendaCiclo[];
  receita_realizada_rs: number;
  custo_total_rs: number;
  // Receita das vendas − custos lançados; definitivo com o ciclo finalizado
  lucro_realizado_rs: number;
  margem_realizada_pct: number | null;
  // Lucro realizado + biomassa na água × preço de hoje; null no ciclo finalizado ou sem biometria/preço
  lucro_estimado_se_despescar_hoje_rs: number | null;
  custo_por_kg_rs: number | null;
  definitivo: boolean;
  usos_pendentes: number;
  valores_recalculados_em: string | null;
  // ROA e ROE sobre o lucro operacional (realizado) e o lucro líquido informado
  rentabilidade: RentabilidadeCiclo;
}

// Cada indicador vem null quando falta a sua entrada (RN-014): nunca mostrar como zero
export interface RentabilidadeCiclo {
  // base usada: a mais recente com data até a despesca final (ou até hoje, ciclo aberto)
  base_data_referencia: string | null;
  ativo_total_rs: number | null;
  patrimonio_liquido_rs: number | null;
  lucro_operacional_rs: number;
  lucro_liquido_rs: number | null;
  roa_operacional_pct: number | null;
  roe_operacional_pct: number | null;
  roa_liquido_pct: number | null;
  roe_liquido_pct: number | null;
  entradas_faltantes: ("base_patrimonial" | "lucro_liquido")[];
}

// Ativo total e patrimônio líquido da organização numa data (base do ROA e do ROE)
export interface BasePatrimonial {
  id: string;
  data_referencia: string;
  ativo_total_rs: number;
  patrimonio_liquido_rs: number;
  observacao: string | null;
  created_at: string;
}

// ── Histórico do viveiro (um item por ciclo, do mais recente ao mais antigo) ──
// Todo campo em reais vem null para CAMPO e VIGIA
export interface EtapaHistorico {
  tipo: TipoEtapa;
  status: StatusEtapa;
  data_inicio: string | null;
  data_fim: string | null;
}

export interface InsumoHistorico {
  insumo_id: string;
  nome: string;
  unidade_uso: string;
  quantidade_total: number;
  custo_total_rs: number | null;
}

export interface SemanaRacao {
  inicio: string;
  fim: string;
  kg: number;
  custo_rs: number | null;
  fca_parcial: number | null;
}

export interface HistoricoCiclo {
  ciclo_id: string;
  status: StatusCiclo;
  data_povoamento: string;
  data_despesca_real: string | null;
  quantidade_pos_larvas: number | null;
  etapas: EtapaHistorico[];
  insumos: InsumoHistorico[];
  racao_total_kg: number;
  racao_custo_rs: number | null;
  racao_por_semana: SemanaRacao[];
  vendas: { quantidade: number; biomassa_total_kg: number; receita_rs: number | null };
  peso_final_g: number | null;
  sobrevivencia_final_pct: number | null;
  // Final no ciclo finalizado, o atual no ativo
  fca: number | null;
  custo_total_rs: number | null;
  lucro_realizado_rs: number | null;
  margem_pct: number | null;
  custo_por_kg_rs: number | null;
}

// ── Preços ────────────────────────────────────────────
export interface PrecoMercado {
  id: string;
  faixa_gramatura_min: number;
  faixa_gramatura_max: number;
  preco_por_kg: number;
  incremento_por_g: number;
  vigencia_inicio: string;
  vigencia_fim: string | null;
  created_at: string;
}

// ── Tabela Alimentar (RF-010, Critério 5) ─────────────
export interface FaixaAlimentarItem {
  peso_g: number;
  taxa_pct: number;
}

export interface TabelaAlimentar {
  id: string;
  nome: string;
  versao: number;
  descricao: string | null;
  is_padrao: boolean;
  ativo: boolean;
  faixas: FaixaAlimentarItem[];
  created_at: string;
  updated_at: string;
}

// ── Trilha de Auditoria (RF-027, Critério 10) ──────────
export interface LogAuditoria {
  id: string;
  usuario_id: string | null;
  usuario_nome: string | null;
  acao: string;
  entidade: string;
  registro_id: string;
  dados_anteriores: Record<string, unknown> | null;
  dados_novos: Record<string, unknown> | null;
  ip_origem: string | null;
  created_at: string;
}

// ── Governança e Administração de Fazendas (RF-002, RF-003) ──
export interface FazendaAdmin {
  id: string;
  nome: string;
  localizacao: string | null;
  area_total_ha: number | null;
  status_ativo: boolean;
  total_viveiros: number;
  organizacao_id: string | null;
  organizacao_nome: string | null;
  codigo_organizacao: string | null;
  created_at: string;
}

export interface MetricasGlobaisAdmin {
  total_usuarios: number;
  gestores: number;
  operadores_campo: number;
  vigias: number;
  usuarios_ativos: number;
  usuarios_bloqueados: number;
  total_fazendas: number;
  fazendas_ativas: number;
  area_total_ha: number;
  total_viveiros: number;
}

export interface GestorAdmin {
  id: string;
  nome_completo: string;
  email: string;
  papel: RoleUsuario;
  telefone_emergencia: string | null;
  ativo: boolean;
  organizacao_id: string | null;
  organizacao_nome: string | null;
  created_at: string;
}

export type RegraArredondamento = "PARA_BAIXO" | "PARA_CIMA" | "PROPORCIONAL";

export interface Organizacao {
  id: string;
  nome: string;
  identificador: string | null;
  moeda: string;
  status_ativo: boolean;
  regra_arredondamento: RegraArredondamento;
  created_at: string;
}

export interface Propriedade {
  id: string;
  organizacao_id: string;
  nome: string;
  localizacao: string | null;
  area_total_ha: number | null;
  status_ativo: boolean;
  created_at: string;
}

export interface PainelNoturno {
  viveiro_id: string;
  viveiro_identificacao: string;
  rondas: RondaNoturna[];
  o2_minimo: number | null;
  o2_maximo: number | null;
  alertas_criticos: number;
}

// ── Modelos do ciclo (espelham src/schemas/modelo_ciclo.py) ──
export interface ParametrosModelo {
  id: string | null;
  l_inf: number;
  k: number;
  t0: number;
  s0: number;
  lambda_: number;
  fonte_crescimento: "ajustado" | "literatura";
  fonte_sobrevivencia: "ajustado" | "literatura";
  pontos_crescimento: number;
  pontos_sobrevivencia: number;
  created_at: string | null;
}

export interface PontoPeso {
  dia: number;
  peso_g: number;
}

export interface PontoSobrevivencia {
  dia: number;
  sobrevivencia_pct: number;
}

export interface CurvaCrescimento {
  parametros: ParametrosModelo;
  dia_atual: number;
  biometrias: PontoPeso[];
  curva: PontoPeso[];
  sobrevivencia_real: PontoSobrevivencia[];
  sobrevivencia_curva: PontoSobrevivencia[];
}

export interface PontoOtimizacao {
  dia: number;
  delta_v_rs: number;
  peso_g: number;
  biomassa_kg: number;
  receita_rs: number;
  custo_rs: number;
  lucro_rs: number;
}

export interface Otimizacao {
  dia_atual: number;
  dia_otimo: number;
  delta_v_max_rs: number;
  dia_otimo_scalar: number;
  delta_v_scalar_rs: number;
  convergiu: boolean;
  serie: PontoOtimizacao[];
  parametros: ParametrosModelo;
  premissas: string[];
}

export type CategoriaRisco = "BAIXO" | "MEDIO" | "ALTO";

export interface RiscoFuzzy {
  score: number;
  categoria: CategoriaRisco;
  fca: number;
  desvio_sobrevivencia: number;
  variacao_racao: number;
  origem: "INFORMADO" | "CALCULADO";
  premissas: string[];
}
