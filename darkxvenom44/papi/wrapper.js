const http = require('http');

let serverStarted = false;
let errorLog = "No errors caught.";

function serveError(port) {
    console.error("Starting error server on port", port);
    const server = http.createServer((req, res) => {
        res.writeHead(500, { 'Content-Type': 'text/plain' });
        res.end("STARTUP ERROR:\n" + errorLog);
    });
    server.listen(port, "0.0.0.0", () => {
        console.log("Error server listening on", port);
    });
}

try {
    const { startServer } = require('./dist/server.js');
    startServer();
    serverStarted = true;
    console.log("Successfully started the real server!");
} catch (e) {
    errorLog = e.stack || e.toString();
    console.error("Caught startup error:", errorLog);
    const port = process.env.PORT ? parseInt(process.env.PORT) : 7860;
    serveError(port);
}

process.on('uncaughtException', (e) => {
    errorLog = e.stack || e.toString();
    console.error("Uncaught exception:", errorLog);
    if (!serverStarted) {
        const port = process.env.PORT ? parseInt(process.env.PORT) : 7860;
        serveError(port);
    }
});

process.on('unhandledRejection', (reason, promise) => {
    errorLog = reason instanceof Error ? reason.stack : String(reason);
    console.error("Unhandled rejection:", errorLog);
    if (!serverStarted) {
        const port = process.env.PORT ? parseInt(process.env.PORT) : 7860;
        serveError(port);
    }
});
