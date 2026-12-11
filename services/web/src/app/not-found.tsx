import Link from "next/link";

/** 404 en español. Una empresa ajena también cae aquí (D-19): no se revela si existe. */
export default function NoEncontrada() {
  return (
    <div className="mx-auto max-w-md space-y-3 py-16 text-center">
      <h1 className="font-heading text-2xl font-semibold tracking-tight">No encontramos esa página</h1>
      <p className="text-sm text-muted-foreground">
        Puede que la dirección esté mal, que la empresa se haya borrado o que no sea de tu cuenta. Si tu sesión
        venció, <Link href="/entrar" className="underline underline-offset-4">vuelve a entrar</Link>.
      </p>
      <p><Link href="/empresas" className="text-sm underline underline-offset-4">Ir a mis empresas</Link></p>
    </div>
  );
}
