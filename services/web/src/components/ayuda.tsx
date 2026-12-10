import { CircleHelp } from "lucide-react";

/** Signo de ayuda con la definición al pasar el cursor o al enfocarlo con el teclado (sin JavaScript). */
export function Ayuda({ texto }: { texto: string }) {
  return (
    <span className="group relative inline-flex align-middle">
      <button type="button" aria-label={texto} className="text-muted-foreground hover:text-foreground focus:outline-none">
        <CircleHelp className="size-3.5" />
      </button>
      <span
        role="tooltip"
        className="pointer-events-none invisible absolute top-5 left-1/2 z-[1000] w-64 -translate-x-1/2 rounded-md border bg-popover p-2 text-xs font-normal leading-snug text-popover-foreground opacity-0 shadow-md transition-opacity group-focus-within:visible group-focus-within:opacity-100 group-hover:visible group-hover:opacity-100"
      >
        {texto}
      </span>
    </span>
  );
}

export const DEFINICION_COLCHON =
  "Colchón de salida: minutos extra que una persona debe salir antes para llegar a tiempo 3 de cada 4 días " +
  "(percentil 75 del retraso menos el retraso medio). Promedio de quienes pasan por corredores medidos.";
