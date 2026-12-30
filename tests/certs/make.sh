#!/bin/sh
# SPDX-License-Identifier: MIT
# Makes the certificates of the simulated servers, of the weather and of the pictures (tests/weather_sim.py). By hand, on a computer with openssl: the results are kept here, because
# the container of the tests has no openssl. They are for tests only and open nothing: the app trusts them nowhere but in the simulator, which puts the
# point of trusted.pem in the place of a real root in the program's memory. The keys of the two roots are deleted, so nobody can sign with them again.
set -eu
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
# as long as the name of ISRG Root X2, and in the same kinds of text, so that it fits into its place
printf '[req]\ndistinguished_name=n\nstring_mask=default\nprompt=no\n[n]\nC=US\nO=Tests of Car Data, not a real CA\nCN=Test Root X2\n[ca]\nbasicConstraints=critical,CA:TRUE\n' > "$work/root.conf"
for ca in trusted other; do
  openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-384 -nodes -config "$work/root.conf" -extensions ca -not_before 20010101000000Z -not_after 20491231235959Z -keyout "$work/$ca.key" -out "$work/$ca.pem"
done
cp "$work/trusted.pem" trusted.pem
leaf() {   # leaf NAME HOST CA END
  printf 'subjectAltName=DNS:%s\nbasicConstraints=CA:FALSE\nkeyUsage=digitalSignature\nextendedKeyUsage=serverAuth\n' "$2" > "$work/leaf.conf"
  openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -subj "/CN=$2" -keyout "$1.key" -out "$work/leaf.csr"
  openssl x509 -req -in "$work/leaf.csr" -CA "$work/$3.pem" -CAkey "$work/$3.key" -extfile "$work/leaf.conf" -not_before 20010101000000Z -not_after "$4" -out "$1.pem"
}
leaf answer api.open-meteo.com trusted 20491231235959Z
leaf pictures raw.githubusercontent.com trusted 20491231235959Z
leaf wrong-name elsewhere.invalid trusted 20491231235959Z
leaf expired api.open-meteo.com trusted 20020101000000Z
leaf untrusted api.open-meteo.com other 20491231235959Z
