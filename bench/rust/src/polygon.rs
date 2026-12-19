//! Collect every ring into a shared vector using Serde's sequence visitor.
use serde::de::{DeserializeSeed, SeqAccess, Visitor};
use serde::{Deserialize, Deserializer};
use std::fmt;

#[derive(Deserialize)]
pub struct Collection {
    features: Vec<Feature>,
}

#[derive(Deserialize)]
struct Feature {
    geometry: Geometry,
}

#[derive(Deserialize)]
struct Geometry {
    #[serde(deserialize_with = "coordinates")]
    coordinates: Vec<f64>,
}

impl Collection {
    pub fn components(mut self) -> Vec<f64> {
        assert_eq!(self.features.len(), 1);
        self.features.pop().unwrap().geometry.coordinates
    }
}

fn coordinates<'de, D: Deserializer<'de>>(d: D) -> Result<Vec<f64>, D::Error> {
    d.deserialize_seq(Rings)
}

struct Rings;

impl<'de> Visitor<'de> for Rings {
    type Value = Vec<f64>;

    fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
        f.write_str("an array of rings")
    }

    fn visit_seq<A: SeqAccess<'de>>(self, mut rings: A) -> Result<Vec<f64>, A::Error> {
        let mut values = Vec::new();
        while rings.next_element_seed(Ring(&mut values))?.is_some() {}
        Ok(values)
    }
}

struct Ring<'a>(&'a mut Vec<f64>);

impl<'de> DeserializeSeed<'de> for Ring<'_> {
    type Value = ();

    fn deserialize<D: Deserializer<'de>>(self, d: D) -> Result<(), D::Error> {
        d.deserialize_seq(self)
    }
}

impl<'de> Visitor<'de> for Ring<'_> {
    type Value = ();

    fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
        f.write_str("an array of coordinate pairs")
    }

    fn visit_seq<A: SeqAccess<'de>>(self, mut ring: A) -> Result<(), A::Error> {
        while let Some(point) = ring.next_element::<[f64; 2]>()? {
            self.0.extend_from_slice(&point);
        }
        Ok(())
    }
}
