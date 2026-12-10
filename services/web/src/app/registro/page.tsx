import { Suspense } from "react";

import { FormularioCuenta } from "@/components/formulario-cuenta";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function RegistroPagina() {
  return (
    <Card className="mx-auto max-w-md">
      <CardHeader>
        <CardTitle>
          <h1>Crear cuenta</h1>
        </CardTitle>
        <CardDescription>Una cuenta por organización. Tus empresas y planillas solo las ves tú.</CardDescription>
      </CardHeader>
      <CardContent>
        <Suspense>
          <FormularioCuenta modo="registro" />
        </Suspense>
      </CardContent>
    </Card>
  );
}
