import { createServer } from "node:http";

const allowedOrigins = new Set([
  "http://localhost:3000",
  "http://localhost:3001",
]);

const server = createServer(async (request, response) => {
  const origin = request.headers.origin;

  if (allowedOrigins.has(origin)) {
    response.setHeader("Access-Control-Allow-Origin", origin);
    response.setHeader("Vary", "Origin");
  }

  response.setHeader("Access-Control-Allow-Methods", "POST, OPTIONS");
  response.setHeader("Access-Control-Allow-Headers", "Content-Type");
  response.setHeader("Content-Type", "application/json");

  if (request.method === "OPTIONS") {
    response.writeHead(204);
    response.end();
    return;
  }

  if (request.method !== "POST" || request.url !== "/auth/login") {
    response.writeHead(404);
    response.end(JSON.stringify({
      error: {
        code: "not_found",
        message: "Not found",
        request_id: "local-test",
      }
    }));
    return;
  }

  let credentials;

  try {
    let body = "";
    for await (const chunk of request) body += chunk;
    credentials = JSON.parse(body);
  } catch {
    response.writeHead(422);
    response.end(JSON.stringify({
      error: {
        code: "invalid_request",
        message: "Invalid JSON",
        request_id: "local-test",
      }
    }));
    return;
  }

  // Delay makes the disabled button and progress text observable.
  await new Promise((resolve) => setTimeout(resolve, 2000));

  if (credentials.email === "wrong@example.test") {
    response.writeHead(401);
    response.end(JSON.stringify({
      error: {
        code: "invalid_credentials",
        message: "Wrong email or password",
        request_id: "local-test",
      }
    }));
    return;
  }

  response.writeHead(200);
  response.end(JSON.stringify({
    access_token: "local-test-token",
    token_type: "bearer",
  }));
});

server.listen(8001, "127.0.0.1", () => {
  console.log("Login test server: http://127.0.0.1:8001");
});
