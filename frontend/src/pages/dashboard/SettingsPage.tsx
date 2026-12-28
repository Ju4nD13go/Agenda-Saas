import { Settings } from 'lucide-react'

import EmptyState from '@/components/EmptyState'
import PageHeader from '@/components/PageHeader'

// Its design PR (8) brings the forms; for now it says what is coming
export default function SettingsPage() {
  return (
    <>
      <PageHeader title="Ajustes" description="Los datos de tu negocio y de tu página de reservas." />
      <EmptyState icon={Settings} title="Aquí vas a cambiar los datos de tu negocio">
        Muy pronto podrás cambiar el nombre, el logo y los horarios de tu negocio.
      </EmptyState>
    </>
  )
}
