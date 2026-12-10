import { Suspense } from "react";

import { FormularioCuenta } from "@/components/formulario-cuenta";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function EntrarPagina() {
  return (
    <Card className="mx-auto max-w-md">
      <CardHeader>
        <CardTitle>
          <h1>Entrar</h1>
        </CardTitle>
        <CardDescription>Con el correo y la contraseña de tu organización.</CardDescription>
      </CardHeader>
      <CardContent>
        <Suspense>
          <FormularioCuenta modo="entrar" />
        </Suspense>
      </CardContent>
    </Card>
  );
}
