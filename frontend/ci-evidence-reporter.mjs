import { JsonReporter } from 'vitest/reporters';

const errorNames = new Set([
  'AssertionError', 'ModuleNotFoundError', 'MODULE_NOT_FOUND',
  'ERR_MODULE_NOT_FOUND', 'TypeError', 'TimeoutError',
]);

// Keep Vitest's JSON counts/verdict untouched; attach only diagnostic metadata.
export default class EvidenceReporter extends JsonReporter {
  constructor(options = {}) {
    super(options);
  }

  async onFinished(files = this.ctx.state.getFiles(), errors = [], coverageMap) {
    function annotate(task, ancestors) {
      const titlePath = [...ancestors, task.each ? '[PARAMETERIZED_TEST]' : task.name];
      if (task.type === 'test') {
        const names = (task.result?.errors ?? []).flatMap(error =>
          [error.name, error.nameStr, error.type, error.code].filter(name => errorNames.has(name)));
        task.meta = { ...task.meta, ciEvidence: { titlePath, errorNames: [...new Set(names)] } };
      } else {
        for (const child of task.tasks ?? []) annotate(child, titlePath);
      }
    }
    for (const file of files) {
      for (const task of file.tasks) annotate(task, []);
    }
    return super.onFinished(files, errors, coverageMap);
  }
}
