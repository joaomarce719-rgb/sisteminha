import { Trash2 } from "lucide-react";

// Lixeira de linha de lista; quem usa pede a confirmação (window.confirm) antes de chamar a API.
export function BotaoExcluir({ rotulo, onClick }: { rotulo: string; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="p-1.5 rounded-lg text-red-500 hover:bg-red-50"
      aria-label={rotulo}
      title={rotulo}
    >
      <Trash2 className="w-4 h-4" />
    </button>
  );
}
