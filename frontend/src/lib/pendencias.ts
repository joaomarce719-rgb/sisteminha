// Mesmo limite do alert_engine (biometria atrasada > 15 dias); manejo: ração é diária.
export const LIMITE_BIOMETRIA_DIAS = 15;
export const LIMITE_MANEJO_DIAS = 2;

export function diasDesde(data: string, hoje: string): number {
  return Math.round((Date.parse(hoje) - Date.parse(data.slice(0, 10))) / 86400000);
}

export function ultimaData(datas: string[]): string | null {
  return datas.length ? datas.map((d) => d.slice(0, 10)).sort().at(-1)! : null;
}
