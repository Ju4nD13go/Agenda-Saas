import { Scissors } from 'lucide-react'

import EmptyState from '@/components/EmptyState'
import PageHeader from '@/components/PageHeader'

// Its design PR (5) brings the list and the form; for now it says what is coming
export default function ServicesPage() {
  return (
    <>
      <PageHeader title="Servicios" description="Lo que ofreces, con su precio y cuánto dura." />
      <EmptyState icon={Scissors} title="Aquí vas a ver tus servicios">
        Muy pronto podrás crearlos y cambiar sus precios desde aquí.
      </EmptyState>
    </>
  )
}
