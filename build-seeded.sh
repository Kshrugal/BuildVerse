#!/bin/bash
set -eu
cd "$(dirname "$0")/engines"
if [ ! -x go/bin/go ]; then
 curl -fsSL https://go.dev/dl/go1.27.5.darwin-arm64.tar.gz -o go.tar.gz
 echo 'fc3e42ad253316ca380b8c79650e5949a2070035240bcba14020400eef19d2b0  go.tar.gz' | shasum -a 256 -c -
 tar xzf go.tar.gz
fi
export GOCACHE="$PWD/gocache" GOPATH="$PWD/gopath" GOTELEMETRY=off
cd gcsource
../go/bin/go build -mod=readonly -o ../seeded ../../seeded.go
