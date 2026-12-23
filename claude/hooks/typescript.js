const fs = require("fs");
const path = require("path");

const [command, config, buildinfo, version] = process.argv.slice(2);

function check(ts) {
    const unrecoverable = [];
    const parsed = ts.getParsedCommandLineOfConfigFile(config, { noEmit: true, incremental: true, tsBuildInfoFile: buildinfo }, { ...ts.sys, onUnRecoverableConfigFileDiagnostic: (diagnostic) => unrecoverable.push(diagnostic) });

    if (parsed === undefined) {
        return [unrecoverable, [], []];
    }

    const builder = ts.createIncrementalProgram({ rootNames: parsed.fileNames, options: parsed.options, projectReferences: parsed.projectReferences, configFileParsingDiagnostics: ts.getConfigFileParsingDiagnostics(parsed) });
    const diagnostics = [...builder.getSyntacticDiagnostics(), ...builder.getOptionsDiagnostics(), ...builder.getGlobalDiagnostics(), ...builder.getSemanticDiagnostics()];
    const program = builder.getProgram();
    const files = [...program.getSourceFiles().map((file) => file.fileName), ...(parsed.options.configFile?.extendedSourceFiles ?? [])];

    builder.emit();

    return [builder.getConfigFileParsingDiagnostics(), ts.sortAndDeduplicateDiagnostics(diagnostics), files];
}

function describe(ts, diagnostic, parsing) {
    const line = diagnostic.file !== undefined && diagnostic.start !== undefined ? diagnostic.file.getLineAndCharacterOfPosition(diagnostic.start).line + 1 : null;

    return { file: diagnostic.file !== undefined ? diagnostic.file.fileName : null, line, code: `TS${diagnostic.code}`, text: ts.flattenDiagnosticMessageText(diagnostic.messageText, "\n").split("\n")[0], parsing };
}

async function checkNative(folder) {
    const { API, DiagnosticCategory } = await import(require.resolve("typescript/unstable/sync", { paths: [folder] }));
    const api = new API({ cwd: path.dirname(config) });
    const shown = (diagnostic) => [DiagnosticCategory.Error, DiagnosticCategory.Warning].includes(diagnostic.category);
    const described = new Map();

    try {
        const program = api.updateSnapshot({ openProjects: [config] }).getProject(config).program;
        const checked = [...program.getSyntacticDiagnostics(), ...program.getProgramDiagnostics(), ...program.getGlobalDiagnostics(), ...program.getSemanticDiagnostics()];

        for (const [diagnostic, parsing] of [...program.getConfigFileParsingDiagnostics().map((diagnostic) => [diagnostic, true]), ...checked.map((diagnostic) => [diagnostic, false])]) {
            const key = [diagnostic.fileName, diagnostic.pos, diagnostic.code, diagnostic.text].join("\0");

            if (shown(diagnostic) && !described.has(key)) {
                described.set(key, describeNative(diagnostic, parsing));
            }
        }

        return { diagnostics: [...described.values()], files: program.getSourceFileNames() };
    } finally {
        api.close();
    }
}

function describeNative(diagnostic, parsing) {
    const line = diagnostic.fileName !== undefined && diagnostic.pos >= 0 ? fs.readFileSync(diagnostic.fileName, "utf8").slice(0, diagnostic.pos).split("\n").length : null;

    return { file: diagnostic.fileName ?? null, line, code: `TS${diagnostic.code}`, text: diagnostic.text.split("\n")[0], parsing };
}

async function main() {
    const folder = path.dirname(fs.realpathSync(command));
    const ts = require(require.resolve("typescript", { paths: [folder] }));

    if (ts.version !== version) {
        return { error: `the TypeScript module is ${ts.version}, not ${version}` };
    }

    if (version.startsWith("7.")) {
        return await checkNative(folder);
    }

    const shown = (diagnostic) => [ts.DiagnosticCategory.Error, ts.DiagnosticCategory.Warning].includes(diagnostic.category);
    const [parsing, checked, files] = check(ts);

    return { diagnostics: [...parsing.filter(shown).map((diagnostic) => describe(ts, diagnostic, true)), ...checked.filter(shown).map((diagnostic) => describe(ts, diagnostic, false))], files };
}

main().then(
    (result) => process.stdout.write(JSON.stringify(result)),
    (error) => process.stdout.write(JSON.stringify({ error: String(error).split("\n")[0] })),
);
