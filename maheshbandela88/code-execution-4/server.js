const express = require('express');
const fs = require('fs');
const path = require('path');
const { exec } = require('child_process');
const uuid = require('uuid');

const app = express();
app.use(express.json());

const PORT = process.env.PORT || 7860;

// Simple Concurrency Queue to prevent CPU thrashing
const MAX_CONCURRENT = 4; // Optimal for 2 vCPU Hugging Face Space
let activeRuns = 0;
const runQueue = [];

function processQueue() {
  if (runQueue.length === 0 || activeRuns >= MAX_CONCURRENT) {
    return;
  }

  const { task, resolve } = runQueue.shift();
  activeRuns++;

  task()
    .then((result) => {
      activeRuns--;
      resolve(result);
      processQueue();
    })
    .catch((err) => {
      activeRuns--;
      resolve({ stdout: '', stderr: err.message, code: 1, signal: null });
      processQueue();
    });
}

function queueRun(task) {
  return new Promise((resolve) => {
    runQueue.push({ task, resolve });
    processQueue();
  });
}

// Helper to run a command with timeout and stdin
function runCommand(command, stdin = '', timeoutMs = 25000) {
  return queueRun(() => {
    return new Promise((resolve) => {
      const child = exec(command, { timeout: timeoutMs }, (error, stdout, stderr) => {
        resolve({
          stdout: stdout || '',
          stderr: stderr || '',
          code: error ? (error.code || 1) : 0,
          signal: error ? (error.signal || null) : null
        });
      });

      if (stdin && child.stdin) {
        child.stdin.write(stdin);
        child.stdin.end();
      }
    });
  });
}

app.post('/api/v2/execute', async (req, res) => {
  const { language, files, stdin } = req.body;

  if (!files || files.length === 0) {
    return res.status(400).json({ error: 'No files provided' });
  }

  const code = files[0].content;
  const runId = uuid.v4();
  const tempDir = path.join('/tmp', runId);

  try {
    fs.mkdirSync(tempDir, { recursive: true });

    let compileCmd = '';
    let runCmd = '';
    let filePath = '';

    const cleanLang = (language || '').toLowerCase();

    if (cleanLang === 'java') {
      const classMatch = code.match(/class\s+([A-Za-z0-9_]+)/);
      const className = classMatch ? classMatch[1] : 'Main';
      filePath = path.join(tempDir, `${className}.java`);
      fs.writeFileSync(filePath, code);
      
      compileCmd = `javac ${filePath}`;
      runCmd = `java -cp ${tempDir} ${className}`;
    } else if (cleanLang === 'cpp' || cleanLang === 'c++') {
      filePath = path.join(tempDir, 'prog.cpp');
      fs.writeFileSync(filePath, code);
      const binaryPath = path.join(tempDir, 'prog.out');
      
      compileCmd = `g++ -O3 ${filePath} -o ${binaryPath}`;
      runCmd = binaryPath;
    } else if (cleanLang === 'python' || cleanLang === 'python3') {
      filePath = path.join(tempDir, 'prog.py');
      fs.writeFileSync(filePath, code);
      runCmd = `python3 ${filePath}`;
    } else if (cleanLang === 'javascript' || cleanLang === 'js') {
      filePath = path.join(tempDir, 'prog.js');
      fs.writeFileSync(filePath, code);
      runCmd = `node ${filePath}`;
    } else {
      return res.status(400).json({ error: `Language ${language} not supported.` });
    }

    if (compileCmd) {
      const compileResult = await runCommand(compileCmd, '', 25000);
      if (compileResult.code !== 0) {
        return res.json({
          run: {
            stdout: '',
            stderr: compileResult.stderr || 'Compilation failed',
            output: compileResult.stderr || 'Compilation failed',
            code: compileResult.code,
            signal: compileResult.signal
          }
        });
      }
    }

    const runResult = await runCommand(runCmd, stdin, 25000);
    const output = runResult.stdout + (runResult.stderr ? '\n' + runResult.stderr : '');

    res.json({
      run: {
        stdout: runResult.stdout,
        stderr: runResult.stderr,
        output: output,
        code: runResult.code,
        signal: runResult.signal
      }
    });

  } catch (err) {
    res.status(500).json({ error: err.message });
  } finally {
    try {
      fs.rmSync(tempDir, { recursive: true, force: true });
    } catch (cleanupErr) {}
  }
});

app.get('/', (req, res) => {
  res.send('Aisprx Code Execution API is running successfully.');
});

app.listen(PORT, () => {
  console.log(`Server is running on port ${PORT}`);
});