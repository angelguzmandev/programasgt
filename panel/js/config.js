// ============================================================
// PROGRAMASGT · Configuración del panel
// ------------------------------------------------------------
// Estas dos claves son PÚBLICAS por diseño: van en el navegador
// de cualquiera. Lo que protege los datos son las reglas RLS de
// la base (supabase/01_esquema.sql).
//
// NUNCA pongas aquí la "secret key" ni la "service_role": esas
// saltan todas las reglas y este repo es público.
// ============================================================

// Dos bases: en tu computadora (127.0.0.1 / localhost) se usa SIEMPRE la de
// PRUEBAS, con datos falsos; publicada en programasgt.art, la REAL. Así un
// experimento nunca toca la tienda de verdad.
const EN_LOCAL = ["127.0.0.1", "localhost", "[::1]"].includes(location.hostname);

const PRODUCCION = { url: "https://ofsxybmioxyezjnzvvwj.supabase.co", clave: "sb_publishable_2nrl2cwnzr1JNRAXgZ0Uzg_EXFKtlff" };
const PRUEBAS = { url: "https://ylndlnczkcjcctrowyti.supabase.co", clave: "sb_publishable_owMYZF9wdEr2rxwwJcX8Vw_BX6Xhne2" };

export const AMBIENTE = EN_LOCAL ? "pruebas" : "produccion";
export const SUPABASE_URL = (EN_LOCAL ? PRUEBAS : PRODUCCION).url;
export const SUPABASE_CLAVE_PUBLICA = (EN_LOCAL ? PRUEBAS : PRODUCCION).clave;

// Soporte de ProgramasGT (botones de "Ayuda por WhatsApp")
export const WHATSAPP_SOPORTE = "50242249306";

// Fotos: lado más largo y calidad al convertir a WebP antes de subir
export const FOTO_LADO_MAX = 1400;
export const FOTO_CALIDAD = 0.85;
