module qaharness

go 1.27.0

require github.com/wop-platform/wop-go-sdk v0.0.0

require (
	github.com/emmansun/gmsm v0.45.0 // indirect
	golang.org/x/crypto v0.57.0 // indirect
)

replace github.com/wop-platform/wop-go-sdk => ../target
