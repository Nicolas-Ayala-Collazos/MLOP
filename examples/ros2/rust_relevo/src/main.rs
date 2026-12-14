//! Native ROS 2 DDS subscriber/publisher for the simulated backup agent.
use ros2_client::{
    Context, ContextOptions, DEFAULT_PUBLISHER_QOS, DEFAULT_SUBSCRIPTION_QOS, MessageTypeName,
    Name, NodeName, NodeOptions,
};
use serde::Deserialize;
use std::time::{Duration, Instant};

const B: u8 = 1;
const CRUCE: u8 = 1;
const DESVIO: u8 = 3;
const META: u8 = 4;

#[derive(Deserialize)]
struct Estado {
    mision: String,
    revision: u64,
    posicion: u8,
    turno: Option<u8>,
    grado: u16,
    meta: u8,
    perfil: String,
}

#[derive(Default)]
struct Relevo {
    preparado_en: Option<u8>,
}

impl Relevo {
    fn observar(&mut self, e: &Estado) -> Option<(u8, bool)> {
        if e.meta != META {
            return None;
        }
        if e.turno == Some(0) && e.posicion == CRUCE && e.perfil == "estres" {
            self.preparado_en = Some(CRUCE);
        }
        if e.turno != Some(B) {
            return None;
        }
        if e.posicion == CRUCE && e.grado == 270 {
            return Some((DESVIO, self.preparado_en == Some(CRUCE)));
        }
        if e.posicion == DESVIO && e.grado == 0 {
            return Some((META, false));
        }
        None
    }
}

fn servir(mision: &str) -> Result<(), Box<dyn std::error::Error>> {
    let domain: u16 = std::env::var("ROS_DOMAIN_ID").unwrap_or_else(|_| "0".to_owned()).parse()?;
    let context = Context::with_options(ContextOptions::new().domain_id(domain))?;
    let mut nodo = context.new_node(
        NodeName::new("/mlop_sim", &format!("agente_b_rust_{mision}"))?,
        NodeOptions::new(),
    )?;
    let ns = format!("/mlop_sim/m{mision}");
    let estado = nodo.create_topic(
        &Name::new(&ns, "estado")?,
        MessageTypeName::new("std_msgs", "String"),
        &DEFAULT_SUBSCRIPTION_QOS,
    )?;
    let orden = nodo.create_topic(
        &Name::new(&ns, "orden")?,
        MessageTypeName::new("std_msgs", "String"),
        &DEFAULT_PUBLISHER_QOS,
    )?;
    let rx = nodo.create_subscription::<String>(&estado, None)?;
    let tx = nodo.create_publisher::<String>(&orden, None)?;
    let spinner = nodo.spinner()?;
    std::thread::spawn(move || {
        let _ = smol::block_on(spinner.spin());
    });

    let mut agente = Relevo::default();
    let mut vista = 0;
    let mut ultimo_envio: Option<(u64, Instant)> = None;
    let limite = Instant::now() + Duration::from_secs(45);
    while Instant::now() < limite {
        if let Some((dato, _)) = rx.take()? {
            let Ok(e) = serde_json::from_str::<Estado>(&dato) else {
                continue;
            };
            if e.mision != mision || e.revision < vista {
                continue;
            }
            vista = e.revision;
            if e.grado == 180 && e.posicion == META && e.meta == META {
                println!("Rust confirmó la llegada a la meta original.");
                return Ok(());
            }
            if e.turno.is_none() && e.grado == 270 {
                println!("Rust observó la parada sin autorización de relevo.");
                return Ok(());
            }
            let recent = ultimo_envio.is_some_and(|(rev, cuando)| {
                rev == e.revision && cuando.elapsed() < Duration::from_millis(200)
            });
            if !recent && let Some((waypoint, preparada)) = agente.observar(&e) {
                // Same compact 90° order as the Python node.
                tx.publish(serde_json::to_string(&(mision, e.revision, B, waypoint))?)?;
                if ultimo_envio.is_none_or(|(rev, _)| rev != e.revision) {
                    println!("Rust ordenó {waypoint} en revisión {}; anticipada={preparada}", e.revision);
                }
                ultimo_envio = Some((e.revision, Instant::now()));
            } else if !recent {
                // Keep anticipatory preparation independent from permission to send.
                let _ = agente.observar(&e);
            }
        } else {
            std::thread::sleep(Duration::from_millis(5));
        }
    }
    Err(std::io::Error::new(std::io::ErrorKind::TimedOut, "Sin confirmación o parada del robot").into())
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mision = std::env::args().nth(1).unwrap_or_default();
    if mision.len() != 8 || !mision.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)) {
        return Err(std::io::Error::new(std::io::ErrorKind::InvalidInput, "Usa un ID de misión de 8 hexadecimales").into());
    }
    servir(&mision)
}

#[cfg(test)]
mod tests {
    use super::*;
    fn estado() -> Estado {
        Estado { mision: "abcd0123".into(), revision: 1, posicion: CRUCE, turno: Some(0),
                 grado: 0, meta: META, perfil: "estres".into() }
    }

    #[test]
    fn preparar_no_es_autorizacion() {
        let mut a = Relevo::default();
        let mut e = estado();
        assert_eq!(a.observar(&e), None);
        e.turno = Some(B);
        assert_eq!(a.observar(&e), None);
        e.grado = 270;
        assert_eq!(a.observar(&e), Some((DESVIO, true)));
        e.posicion = DESVIO;
        e.grado = 0;
        assert_eq!(a.observar(&e), Some((META, false)));
    }

    #[test]
    fn se_rechaza_otra_meta_y_el_aislamiento() {
        let mut a = Relevo::default();
        let mut e = estado();
        e.turno = Some(B);
        e.grado = 270;
        e.meta = 3;
        assert_eq!(a.observar(&e), None);
        e.meta = META;
        e.turno = None;
        assert_eq!(a.observar(&e), None);
    }
}
