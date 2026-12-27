.PHONY: run test build pc db up down smoke

# Start only Postgres in Docker, then run the server locally with live code.
db:
	docker compose up -d db

run:
	DATABASE_URL=$${DATABASE_URL:-postgres://koda:koda@localhost:5432/koda?sslmode=disable} go run ./cmd/server

build:
	go build -o bin/server ./cmd/server

# The Windows app. SERVER=https://… builds in the address of a server for online play
pc:
	GOOS=windows GOARCH=amd64 go build -trimpath -ldflags "-s -w -H windowsgui -X main.server=$(SERVER)" -o bin/Koda.exe ./cmd/koda-pc

test:
	go vet ./...
	go test ./...

# Full stack in Docker: Postgres + game server on http://localhost:8080
up:
	docker compose up --build -d

down:
	docker compose down

smoke:
	scripts/smoke.sh http://localhost:8080
