#!/usr/bin/env node
/**
 * 把 HelloAgents 方案包转换为 issues/*.csv 快照（v2 默认：`helloagents/plan_v2/<方案目录>/{manifest.md,tracks/**,outputs/{why,how,task}.md}`；v1 兼容：`helloagents/plan/<方案目录>/{why,how,task}.md`）。
 *
 * 设计目标：
 * - 面向协作：产出可维护的 issues CSV（会议落盘“任务边界合同”）
 * - 可追溯：每行必须带 refs（尽量精确到 plan 文件的 path:line）
 * - 可执行：默认状态为“未开始/未提交”，便于配合 HelloAgents_v8 内置 CSV 执行模式在新会话逐条闭环
 * - Excel 友好：CSV 用 UTF-8 with BOM（\uFEFF）
 *
 * 注意：
 * - 禁止脑补业务细节：v2 默认尽量从 `manifest + tracks + outputs` 抽取；v1 兼容从 why/how/task 抽取；不足则用“待补充”占位，不虚构接口/字段/枚举等事实。
 * - 粒度默认：优先按 `outputs/task.md`（v2）或 `task.md`（v1）的 `### 1.1 ...` 这类子标题拆分；若无子标题，则按 `## 1. ...` 拆分。
 */

import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';

const ISSUE_FIELDS = [
  'id',
  'priority',
  'phase',
  'area',
  'title',
  'description',
  'acceptance_criteria',
  'test_mcp',
  'review_initial_requirements',
  'review_regression_requirements',
  'dev_state',
  'review_initial_state',
  'review_regression_state',
  'git_state',
  'task_node_id',
  'traceId',
  'interface_id',
  'evidence_id',
  'release_gate_refs',
  'task_status_snapshot',
  'status_sync_mode_snapshot',
  'status_sync_enabled_snapshot',
  'status_sync_conflict_policy_snapshot',
  'sync_batch_id',
  'updated_at',
  'source_mode',
  'owner',
  'refs',
  'notes',
];

function nowTs() {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  return (
    `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}` +
    `_${pad(d.getHours())}-${pad(d.getMinutes())}-${pad(d.getSeconds())}`
  );
}

function normalizeRelPath(p) {
  return String(p || '').trim().replaceAll('\\', '/');
}

function toSlug(value) {
  let s = String(value || '').trim();
  s = s.replaceAll(' ', '-').replaceAll('_', '-');
  // 允许中文、字母数字、下划线、短横线
  s = s.replace(/[^\w\u4e00-\u9fff-]+/gu, '-');
  s = s.replace(/-{2,}/g, '-').replace(/^-+|-+$/g, '');
  return s ? s.toLowerCase() : 'plan';
}

function safePrefixFromPlanDir(planDirName) {
  const m = String(planDirName || '').match(/^(\d{8})/);
  if (m) return `HA${m[1]}`;
  return 'HA';
}

function stripHeadingNumber(raw) {
  const s = String(raw || '').trim();
  // 支持两种常见格式：
  // - "0. 标题"（数字后带点）
  // - "1.1 标题"（数字后直接空格）
  const m = s.match(/^(\d+(?:\.\d+)*)(?:\.\s*|\s+)(.+)$/);
  if (!m) return { number: '', title: s };
  return { number: String(m[1] || '').trim(), title: String(m[2] || '').trim() };
}

function parseTaskBlocks(taskLines) {
  const blocks = [];
  let current = null;

  const flush = (endLine) => {
    if (!current) return;
    current.end_line = endLine;
    blocks.push(current);
    current = null;
  };

  for (let i = 0; i < taskLines.length; i++) {
    const lineNo = i + 1;
    const line = taskLines[i];
    const m2 = line.match(/^##\s+(.+?)\s*$/);
    const m3 = line.match(/^###\s+(.+?)\s*$/);
    if (m2 || m3) {
      flush(lineNo - 1);
      const rawHeading = (m2 ? m2[1] : m3[1]) || '';
      const { number, title } = stripHeadingNumber(rawHeading);
      current = {
        level: m2 ? 2 : 3,
        number,
        title,
        raw_heading: String(rawHeading).trim(),
        start_line: lineNo,
        end_line: lineNo,
        content_lines: [],
      };
      continue;
    }

    if (current) current.content_lines.push(line);
  }

  flush(taskLines.length);
  return blocks;
}

function matchCheckboxLine(line) {
  // 兼容常见写法：
  // - GitHub task list: [ ] / [x]
  // - 人工标记： [√] / [✓] / [✔] / [✅]
  return String(line || '').match(/^\s*-\s*\[(?:\s|x|X|√|✓|✔|✅)\]\s*(.+?)\s*$/u);
}

function hasCheckbox(text) {
  for (const line of String(text || '').split(/\r?\n/)) {
    if (matchCheckboxLine(line)) return true;
  }
  return false;
}

function selectIssueBlocks(blocks) {
  const level2 = blocks.filter((b) => b.level === 2);
  const level3 = blocks.filter((b) => b.level === 3);
  if (level3.length > 0) {
    const level2Sorted = [...level2].sort((a, b) => a.start_line - b.start_line);
    const hasChild = new Set();

    // 以“最近的上一个 ## 标题”为父级，判断哪些 ## 是 ### 的容器
    for (const child of level3) {
      let parent = null;
      for (const p of level2Sorted) {
        if (p.start_line < child.start_line) parent = p;
        else break;
      }
      if (parent) hasChild.add(parent.start_line);
    }

    const selected = [];
    for (const b of level2Sorted) {
      const isContainer = hasChild.has(b.start_line);
      const contentText = b.content_lines.join('\n').trim();

      // 非容器的 ##：即使没有 checkbox，也保留（例如“报表：无”这类说明）
      if (!isContainer) {
        if (contentText) selected.push(b);
        continue;
      }

      // 容器 ##：仅当自身也包含 checkbox 任务时保留，避免重复/噪声
      if (hasCheckbox(contentText)) selected.push(b);
    }

    // ### 子标题总是保留（默认粒度）
    selected.push(...level3);
    return selected;
  }
  return level2;
}

function extractCheckboxItems(text, limit = 12) {
  const out = [];
  for (const line of String(text || '').split(/\r?\n/)) {
    const m = matchCheckboxLine(line);
    if (!m) continue;
    const v = String(m[1] || '').trim();
    if (!v) continue;
    out.push(v);
    if (out.length >= limit) break;
  }
  return out;
}

function extractTaskNodeId(contentLines) {
  for (const raw of contentLines || []) {
    const match = String(raw || '').match(/^\s*<!--\s*HA_TASK_NODE_ID:\s*([^>]+?)\s*-->\s*$/);
    if (match) return String(match[1] || '').trim();
  }
  return '';
}

function extractTaskStatusChar(contentLines) {
  for (const raw of contentLines || []) {
    const match = String(raw || '').match(/^\s*-\s*\[([ √X\-?])\]\s+(.+?)\s*$/u);
    if (match) return match[1] || ' ';
  }
  return ' ';
}

function extractTaskRefs(contentLines) {
  const refs = [];
  let inRefs = false;
  for (const raw of contentLines || []) {
    const line = String(raw || '').trim();
    if (!line) continue;
    if (line === 'Refs:') {
      inRefs = true;
      continue;
    }
    if (inRefs) {
      const match = line.match(/^-\s*@track:\s+(.+?)\s*$/);
      if (match) {
        refs.push(String(match[1] || '').trim());
        continue;
      }
      inRefs = false;
    }
  }
  return refs;
}

function mapTaskStatusToDevState(statusChar) {
  if (statusChar === '√') return '已完成';
  if (statusChar === 'X') return '进行中';
  return '未开始';
}

function upsertNoteToken(notes, key, value) {
  const prefix = `${key}=`;
  const tokens = String(notes || '')
    .split(/[;；\n]+/)
    .map((item) => String(item || '').trim())
    .filter(Boolean)
    .filter((item) => !item.startsWith(prefix));
  tokens.push(`${key}=${value}`);
  return tokens.join('; ');
}

function buildTaskNodeLookup(taskLines) {
  const lookup = {
    byTaskNodeId: new Map(),
    byInterfaceId: new Map(),
    byTaskToken: new Map(),
    byTraceId: new Map(),
  };
  const blocks = parseTaskBlocks(taskLines).filter((block) => block.level === 3);
  for (const block of blocks) {
    const taskNodeId = extractTaskNodeId(block.content_lines);
    if (!taskNodeId) continue;
    const statusChar = extractTaskStatusChar(block.content_lines);
    const refs = extractTaskRefs(block.content_lines);
    const inlineTokens = Array.from(String(block.raw_heading || '').matchAll(/`([^`]+)`/g)).map((match) => String(match[1] || '').trim());
    const entry = {
      taskNodeId,
      statusChar,
      refs,
      title: String(block.title || '').trim(),
      number: String(block.number || '').trim(),
    };
    lookup.byTaskNodeId.set(taskNodeId, entry);
    inlineTokens.forEach((token) => {
      if (!token || lookup.byTaskToken.has(token)) return;
      lookup.byTaskToken.set(token, entry);
      if (token.startsWith('IF-') && !lookup.byInterfaceId.has(token)) lookup.byInterfaceId.set(token, entry);
    });
    refs.forEach((ref) => {
      const traceMatch = String(ref).match(/traceId[:：]?\s*([^\s/]+)/i);
      if (traceMatch && traceMatch[1] && !lookup.byTraceId.has(traceMatch[1])) {
        lookup.byTraceId.set(traceMatch[1], entry);
      }
    });
  }
  return lookup;
}

function splitByCheckboxSegments(taskBlock) {
  const segments = [];
  let current = null;

  const flush = () => {
    if (!current) return;
    segments.push(current);
    current = null;
  };

  for (let i = 0; i < taskBlock.content_lines.length; i++) {
    const line = taskBlock.content_lines[i];
    const m = matchCheckboxLine(line);
    if (m) {
      flush();
      current = {
        start_idx: i,
        checkbox_text: String(m[1] || '').trim(),
        lines: [line],
      };
      continue;
    }
    if (current) current.lines.push(line);
  }
  flush();
  return segments;
}

function expandIssueBlocksByCheckbox(issueBlocks) {
  // 当 task.md 已经有 ### 子标题时，默认粒度已足够细；避免重复拆分
  if (issueBlocks.some((b) => b.level === 3)) return issueBlocks;

  const expanded = [];
  for (const block of issueBlocks) {
    if (block.level !== 2) {
      expanded.push(block);
      continue;
    }

    const segments = splitByCheckboxSegments(block);
    if (segments.length === 0) {
      expanded.push(block);
      continue;
    }

    for (const seg of segments) {
      const { number, title } = stripHeadingNumber(seg.checkbox_text);
      const startLine = block.start_line + 1 + seg.start_idx;
      expanded.push({
        level: 3,
        number: number || block.number || '',
        title: title || seg.checkbox_text || block.title || '待补充：任务标题与验收目标',
        raw_heading: seg.checkbox_text,
        start_line: startLine,
        end_line: startLine,
        content_lines: seg.lines,
      });
    }
  }
  return expanded;
}

function extractInlineCommands(text, limit = 8) {
  const cmds = [];
  for (const line of String(text || '').split(/\r?\n/)) {
    if (!line.includes('命令：') && !line.includes('验证：')) continue;
    const matches = [...line.matchAll(/`([^`]+)`/g)].map((m) => String(m[1] || '').trim());
    for (const v of matches) {
      if (!v) continue;
      cmds.push(v);
      if (cmds.length >= limit) return cmds;
    }
  }
  return cmds;
}

function extractPaths(text) {
  const s = String(text || '');
  if (!s) return [];
  const cleaned = [];

  // 1) 优先提取反引号中的“路径样式”文本（最常见且能保留中文）
  for (const m of s.matchAll(/`([^`]+)`/g)) {
    const raw = String(m[1] || '').trim();
    if (!raw) continue;
    if (!raw.includes('/') && !raw.includes('\\')) continue;
    cleaned.push(normalizeRelPath(raw));
  }

  // 2) 再做一次泛化提取（允许中文，兜底捕获未加反引号的路径片段）
  const hits = [...s.matchAll(/([A-Za-z0-9_.\u4e00-\u9fff-]+[\\/][A-Za-z0-9_\u4e00-\u9fff./\\-]+)/gu)].map(
    (m) => String(m[1] || '')
  );
  for (const h of hits) {
    const p = normalizeRelPath(h).replace(/^[`"'\s]+|[`"'\s，,；;。.]+$/g, '');
    if (!p.includes('/')) continue;
    if (p.length < 3) continue;
    cleaned.push(p);
  }

  const seen = new Set();
  const out = [];
  for (const p of cleaned) {
    const k = p.toLowerCase();
    if (seen.has(k)) continue;
    seen.add(k);
    out.push(p);
  }
  return out;
}

const DEFAULT_AREA_CONFIG_FILENAME = 'helloagents_plan_to_issues_csv.config.json';

function uniqLower(list) {
  const seen = new Set();
  const out = [];
  for (const raw of list || []) {
    const v = String(raw || '').trim();
    if (!v) continue;
    const k = v.toLowerCase();
    if (seen.has(k)) continue;
    seen.add(k);
    out.push(v);
  }
  return out;
}

function defaultAreaInferenceConfig() {
  return {
    default_area: 'auto', // auto | backend | frontend | both
    backend: {
      keywords: [
        '后端',
        'backend',
        'api',
        'controller',
        'service',
        'mapper',
        'repository',
        'dao',
        'spring',
        'springboot',
        'mybatis',
        'jpa',
        'hibernate',
        'grpc',
        'kafka',
        'redis',
        'mysql',
        'postgres',
        'sqlserver',
      ],
      path_hints: ['src/main/java', 'src/main/kotlin', 'src/main/resources', 'backend', 'server', 'api'],
    },
    frontend: {
      keywords: [
        '前端',
        'frontend',
        'ui',
        '页面',
        'react',
        'vue',
        'angular',
        'svelte',
        'next',
        'nuxt',
        'vite',
        'webpack',
        'rollup',
        'antd',
        'antdv',
        'tailwind',
      ],
      path_hints: ['frontend', 'web', 'client', 'ui', 'src/pages', 'src/components'],
    },
  };
}

function readJsonIfExists(filePath) {
  if (!fs.existsSync(filePath)) return null;
  const text = fs.readFileSync(filePath, 'utf8');
  try {
    return JSON.parse(text);
  } catch (e) {
    const msg = e && typeof e === 'object' && 'message' in e ? String(e.message) : String(e);
    throw new Error(`解析 JSON 失败：${filePath}；${msg}`);
  }
}

function readPackageJsonKind(pkgPath) {
  const pkg = readJsonIfExists(pkgPath);
  if (!pkg) return { frontend: false, backend: false };

  const deps = {
    ...(pkg.dependencies || {}),
    ...(pkg.devDependencies || {}),
    ...(pkg.peerDependencies || {}),
  };
  const names = Object.keys(deps).map((x) => String(x || '').toLowerCase());

  const hasAny = (list) => list.some((x) => names.includes(String(x).toLowerCase()));

  const frontendDeps = ['react', 'react-dom', 'next', 'vue', 'nuxt', 'svelte', '@angular/core'];
  const frontendTools = ['vite', 'webpack', 'rollup', 'parcel', 'storybook'];
  const backendDeps = ['express', 'koa', 'fastify', '@nestjs/core', 'hapi', 'prisma', 'typeorm'];

  const frontend = hasAny(frontendDeps) || hasAny(frontendTools);
  const backend = hasAny(backendDeps);

  return { frontend, backend };
}

function discoverRepoAreaProfile(repoRoot) {
  const backendHints = new Set();
  const frontendHints = new Set();

  let backend = false;
  let frontend = false;

  const backendName = /(backend|server|api|service|boot|spring)/i;
  const frontendName = /(frontend|client|web|ui|admin|portal)/i;

  const backendMarkerFiles = ['pom.xml', 'build.gradle', 'build.gradle.kts', 'go.mod', 'Cargo.toml', 'requirements.txt', 'pyproject.toml'];

  const checkDirRoot = (dirName, dirPath) => {
    const dn = String(dirName || '').trim();
    if (!dn) return;
    const lower = dn.toLowerCase();

    if (backendName.test(dn)) backendHints.add(lower);
    if (frontendName.test(dn)) frontendHints.add(lower);

    if (fs.existsSync(path.join(dirPath, 'package.json'))) {
      const kind = readPackageJsonKind(path.join(dirPath, 'package.json'));
      if (kind.frontend) {
        frontend = true;
        frontendHints.add(lower);
      }
      if (kind.backend) {
        backend = true;
        backendHints.add(lower);
      }
    }

    for (const marker of backendMarkerFiles) {
      if (fs.existsSync(path.join(dirPath, marker))) {
        backend = true;
        backendHints.add(lower);
        break;
      }
    }

    // 典型 Java 目录结构也算后端信号（无需递归扫描）
    if (fs.existsSync(path.join(dirPath, 'src/main/java')) || fs.existsSync(path.join(dirPath, 'src/main/kotlin'))) {
      backend = true;
      backendHints.add(lower);
    }

    // 典型前端结构信号
    if (fs.existsSync(path.join(dirPath, 'src/pages')) || fs.existsSync(path.join(dirPath, 'src/components'))) {
      frontend = true;
      frontendHints.add(lower);
    }
  };

  // repo 根目录 marker
  if (fs.existsSync(path.join(repoRoot, 'package.json'))) {
    const kind = readPackageJsonKind(path.join(repoRoot, 'package.json'));
    if (kind.frontend) frontend = true;
    if (kind.backend) backend = true;
  }
  for (const marker of backendMarkerFiles) {
    if (fs.existsSync(path.join(repoRoot, marker))) {
      backend = true;
      break;
    }
  }
  if (fs.existsSync(path.join(repoRoot, 'src/pages')) || fs.existsSync(path.join(repoRoot, 'src/components'))) frontend = true;
  if (fs.existsSync(path.join(repoRoot, 'src/main/java')) || fs.existsSync(path.join(repoRoot, 'src/main/kotlin'))) backend = true;

  // 顶层目录 marker（限制数量，避免大仓库开销）
  const entries = fs.readdirSync(repoRoot, { withFileTypes: true }).slice(0, 80);
  for (const ent of entries) {
    if (!ent.isDirectory()) continue;
    const dirName = ent.name;
    const dirPath = path.join(repoRoot, dirName);
    checkDirRoot(dirName, dirPath);
  }

  const defaultArea = backend && !frontend ? 'backend' : frontend && !backend ? 'frontend' : 'both';

  return {
    defaultArea,
    backendPathHints: [...backendHints].sort(),
    frontendPathHints: [...frontendHints].sort(),
  };
}

function normalizeAreaConfig(raw) {
  const base = defaultAreaInferenceConfig();
  if (!raw || typeof raw !== 'object') return base;

  const cfg = {
    default_area: typeof raw.default_area === 'string' ? raw.default_area : base.default_area,
    backend: {
      keywords: Array.isArray(raw.backend?.keywords) ? raw.backend.keywords : base.backend.keywords,
      path_hints: Array.isArray(raw.backend?.path_hints) ? raw.backend.path_hints : base.backend.path_hints,
    },
    frontend: {
      keywords: Array.isArray(raw.frontend?.keywords) ? raw.frontend.keywords : base.frontend.keywords,
      path_hints: Array.isArray(raw.frontend?.path_hints) ? raw.frontend.path_hints : base.frontend.path_hints,
    },
  };

  cfg.default_area = String(cfg.default_area || '').trim().toLowerCase() || 'auto';
  cfg.backend.keywords = uniqLower(cfg.backend.keywords);
  cfg.backend.path_hints = uniqLower(cfg.backend.path_hints);
  cfg.frontend.keywords = uniqLower(cfg.frontend.keywords);
  cfg.frontend.path_hints = uniqLower(cfg.frontend.path_hints);

  return cfg;
}

function mergeAreaConfig(base, ext) {
  const out = normalizeAreaConfig(base);
  const e = normalizeAreaConfig(ext);

  // default_area：外部覆盖优先（便于 repo 定制）
  out.default_area = e.default_area || out.default_area;

  out.backend.keywords = uniqLower([...out.backend.keywords, ...e.backend.keywords]);
  out.backend.path_hints = uniqLower([...out.backend.path_hints, ...e.backend.path_hints]);
  out.frontend.keywords = uniqLower([...out.frontend.keywords, ...e.frontend.keywords]);
  out.frontend.path_hints = uniqLower([...out.frontend.path_hints, ...e.frontend.path_hints]);

  return out;
}

function resolveAreaConfigPath(repoRoot, args) {
  const p = String(args.areaConfig || '').trim();
  if (p) return path.isAbsolute(p) ? p : path.resolve(repoRoot, p);
  return path.resolve(repoRoot, DEFAULT_AREA_CONFIG_FILENAME);
}

function buildAreaContext(repoRoot, args) {
  const baseCfg = defaultAreaInferenceConfig();

  const repoProfile = args.noAreaAutodiscover ? { defaultArea: 'both', backendPathHints: [], frontendPathHints: [] } : discoverRepoAreaProfile(repoRoot);

  const configPath = resolveAreaConfigPath(repoRoot, args);
  const hasExplicitConfigPath = Boolean(String(args.areaConfig || '').trim());
  const rawCfg = readJsonIfExists(configPath);
  if (!rawCfg && hasExplicitConfigPath && !args.initAreaConfig) {
    throw new Error(`未找到 --area-config 指定的文件：${configPath}`);
  }

  // base + repo autodiscover + user config override
  const autoCfg = {
    default_area: 'auto',
    backend: { keywords: [], path_hints: repoProfile.backendPathHints },
    frontend: { keywords: [], path_hints: repoProfile.frontendPathHints },
  };
  const effectiveCfg = mergeAreaConfig(mergeAreaConfig(baseCfg, autoCfg), rawCfg || {});

  const defaultArea =
    effectiveCfg.default_area === 'backend' || effectiveCfg.default_area === 'frontend' || effectiveCfg.default_area === 'both'
      ? effectiveCfg.default_area
      : repoProfile.defaultArea;

  return {
    configPath,
    repoProfile,
    effectiveCfg,
    defaultArea,
    backendKeywords: uniqLower(effectiveCfg.backend.keywords).map((x) => x.toLowerCase()),
    frontendKeywords: uniqLower(effectiveCfg.frontend.keywords).map((x) => x.toLowerCase()),
    backendPathHints: uniqLower(effectiveCfg.backend.path_hints).map((x) => x.toLowerCase()),
    frontendPathHints: uniqLower(effectiveCfg.frontend.path_hints).map((x) => x.toLowerCase()),
  };
}

function writeInitAreaConfig(filePath, template) {
  const dir = path.dirname(filePath);
  if (dir) fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(filePath, JSON.stringify(template, null, 2) + '\n', { encoding: 'utf8' });
}

function inferArea(text, areaCtx) {
  const t = String(text || '').toLowerCase();
  const paths = extractPaths(text).map((p) => p.toLowerCase());

  let backendHit = false;
  let frontendHit = false;

  backendHit ||= areaCtx.backendKeywords.some((kw) => t.includes(kw));
  frontendHit ||= areaCtx.frontendKeywords.some((kw) => t.includes(kw));

  backendHit ||= paths.some((p) => areaCtx.backendPathHints.some((h) => h && p.includes(h)));
  frontendHit ||= paths.some((p) => areaCtx.frontendPathHints.some((h) => h && p.includes(h)));

  for (const p of paths) {
    if (
      p.endsWith('.java') ||
      p.endsWith('.kt') ||
      p.endsWith('.go') ||
      p.endsWith('.cs') ||
      p.endsWith('.py') ||
      p.endsWith('.php') ||
      p.endsWith('.rb') ||
      p.endsWith('/pom.xml') ||
      p.endsWith('/build.gradle') ||
      p.endsWith('/build.gradle.kts') ||
      p.endsWith('/go.mod') ||
      p.endsWith('/cargo.toml')
    ) {
      backendHit = true;
    }
    if (p.endsWith('.vue') || p.endsWith('.tsx') || p.endsWith('.jsx') || p.includes('/vite.config.')) {
      frontendHit = true;
    }
  }

  if (backendHit && frontendHit) return 'both';
  if (backendHit) return 'backend';
  if (frontendHit) return 'frontend';
  return areaCtx.defaultArea || 'both';
}

function defaultTestMcp(area) {
  if (area === 'backend') return 'AUTOSERVER';
  if (area === 'frontend') return 'AUTOFRONTEND';
  return 'AUTOE2E';
}

function compactOneLine(text, maxLen = 220) {
  let s = String(text || '').replaceAll('\r', ' ').replaceAll('\n', ' ').trim();
  s = s.replace(/\s{2,}/g, ' ');
  if (s.length <= maxLen) return s;
  return s.slice(0, maxLen - 3) + '...';
}

function countChineseChars(text) {
  const m = String(text || '').match(/[\u4e00-\u9fff]/g);
  return m ? m.length : 0;
}

function looksLikePath(text) {
  const t = normalizeRelPath(text);
  if (!t) return false;
  if (/^[A-Za-z]:\//.test(t)) return true;
  if (t.startsWith('./') || t.startsWith('../')) return true;
  if (!t.includes('/')) return false;

  // 常见“文件/路径”特征：包含扩展名或常见顶层目录
  if (/\.[A-Za-z0-9]{1,6}(?::\d+(?::\d+)?)?$/.test(t)) return true;
  if (
    t.startsWith('src/') ||
    t.startsWith('docs/') ||
    t.startsWith('helloagents/') ||
    t.startsWith('evidence/') ||
    t.startsWith('.codex/') ||
    t.startsWith('.claude/') ||
    t.startsWith('issues/') ||
    t.startsWith('ledgers/')
  ) {
    return true;
  }

  // 有多段路径且任意段包含点号（像文件名）
  const segs = t.split('/').filter(Boolean);
  if (segs.length >= 2 && segs.some((x) => x.includes('.'))) return true;
  return false;
}

function stripMarkdownToHumanText(text) {
  let s = String(text || '');
  if (!s) return '';

  // 去掉 fenced code block（避免把命令/SQL/代码堆进 description）
  s = s.replace(/```[\s\S]*?```/g, '');

  // 链接/图片：保留可读文本
  s = s.replace(/!\[([^\]]*)\]\([^)]+\)/g, '$1');
  s = s.replace(/\[([^\]]+)\]\([^)]+\)/g, '$1');

  // inline code：如果像路径则移除，否则仅去掉反引号
  s = s.replace(/`([^`]+)`/g, (_m, inner) => {
    const v = String(inner || '').trim();
    if (!v) return '';
    if (looksLikePath(v)) return '';
    return v;
  });

  // 兜底移除“裸露路径片段”（仅移除明显形态，避免误伤中文）
  s = s.replace(/([A-Za-z0-9_.-]+[\\/][A-Za-z0-9_.\/\\-]+\.[A-Za-z0-9]{1,6})/g, '');

  // 压缩空白
  s = s.replace(/\s+/g, ' ').trim();
  return s;
}

function sanitizeTitle(rawTitle) {
  let s = stripMarkdownToHumanText(rawTitle);
  // 去掉常见文件名/扩展名残留（避免 title 像代码符号）
  s = s.replace(/\b[A-Za-z0-9_.-]+\.(java|kt|go|cs|py|ts|tsx|jsx|vue|sql|xml|yaml|yml|json|md|ps1)\b/gi, '');
  s = s.replace(/\s+/g, ' ').trim();

  // 如果完全没有中文字符，按“中文先行”规则包一层
  if (s && countChineseChars(s) === 0) {
    s = `对齐并完善功能实现与验收口径（${compactOneLine(s, 48)}）`;
  }
  return s;
}

function ensureDescriptionHardRules(description) {
  let d = String(description || '').replaceAll('\r', ' ').replaceAll('\n', ' ').trim();

  // 强制四段（防止误拼接导致缺段）
  const required = ['现象/影响：', '目标/期望结果：', '验收重点：', '不包含：'];
  for (const label of required) {
    if (!d.includes(label)) {
      // 这里不做复杂重写，直接补齐缺段占位，避免生成不合格 CSV
      d += d ? `；${label}待补充` : `${label}待补充`;
    }
  }

  // 强制不少于 80 个中文字符（按当前内置导出规则口径）
  const extra =
    '；补充说明：当前方案信息偏少，请补充影响对象、出现频率、风险与边界，确保会议可讨论且执行不跑偏。';
  while (countChineseChars(d) < 80) d += extra;

  // 禁止残留反引号/路径（尽量避免 title/description 里堆实现细节）
  d = stripMarkdownToHumanText(d);
  // stripMarkdownToHumanText 可能会缩短内容，再补一次长度门槛
  while (countChineseChars(d) < 80) d += extra;

  return d;
}

function extractSection(mdLines, keywords) {
  const headings = [];
  for (let i = 0; i < mdLines.length; i++) {
    const lineNo = i + 1;
    const m = mdLines[i].match(/^(#{1,6})\s+(.+?)\s*$/);
    if (!m) continue;
    headings.push({ lineNo, level: m[1].length, title: String(m[2] || '').trim() });
  }

  const match = (title) => keywords.some((k) => String(title).includes(k));
  for (let i = 0; i < headings.length; i++) {
    const h = headings[i];
    if (!match(h.title)) continue;
    let end = mdLines.length;
    for (let j = i + 1; j < headings.length; j++) {
      const nxt = headings[j];
      if (nxt.level <= h.level) {
        end = nxt.lineNo - 1;
        break;
      }
    }
    const content = mdLines.slice(h.lineNo, end).join('\n').trim();
    if (content) return { lineNo: h.lineNo, content };
  }
  return { lineNo: 0, content: '' };
}

function extractFrmTokens(text) {
  const tokens = [...String(text || '').matchAll(/\bfrm[A-Za-z0-9_]+\b/g)].map((m) => String(m[0] || ''));
  const seen = new Set();
  const out = [];
  for (const t of tokens) {
    const k = t.toLowerCase();
    if (seen.has(k)) continue;
    seen.add(k);
    out.push(t);
  }
  return out;
}

function findFirstLine(mdLines, needle) {
  if (!needle) return 0;
  for (let i = 0; i < mdLines.length; i++) {
    if (mdLines[i].includes(needle)) return i + 1;
  }
  return 0;
}

function buildRefs({ planRelDir, taskBlock, whyLines, howLines }) {
  const refs = [];
  const base = planRelDir.replace(/\/+$/g, '');

  refs.push(`${base}/task.md:${taskBlock.start_line}`);
  refs.push(`${base}/why.md:1`);
  refs.push(`${base}/how.md:1`);

  for (const token of extractFrmTokens(taskBlock.raw_heading)) {
    const ln = findFirstLine(howLines, token);
    if (ln) {
      refs.push(`${base}/how.md:${ln}`);
      break;
    }
  }

  for (const p0 of extractPaths(taskBlock.content_lines.join('\n'))) {
    const p = normalizeRelPath(p0);
    if (/^[A-Za-z]:\//.test(p)) continue;
    if (
      p.startsWith('evidence/') ||
      p.startsWith('issues/') ||
      p.startsWith('ledgers/') ||
      p.startsWith('doc_dev/') ||
      p.startsWith('his-boot-mini/') ||
      p.startsWith('his-ui-admin-vben/') ||
      p.startsWith('his-web/')
    ) {
      refs.push(`${p}:1`);
    }
  }

  const seen = new Set();
  const out = [];
  for (const r of refs) {
    const k = r.toLowerCase();
    if (seen.has(k)) continue;
    seen.add(k);
    out.push(r);
  }
  return out.join('; ');
}

function buildDescription({ issueTitle, whyLines, howLines, taskBlock }) {
  const { content: background } = extractSection(whyLines, ['## 背景', '背景', '需求背景']);
  const { content: goal } = extractSection(whyLines, ['## 目标', '目标']);
  const { content: outScope } = extractSection(whyLines, ['范围外', 'Out of scope', '不做']);

  const background1 =
    stripMarkdownToHumanText(compactOneLine(background, 220)) || '待补充：未找到“背景/需求背景”有效内容，请补齐影响对象与现象描述';
  let goal1 = stripMarkdownToHumanText(compactOneLine(goal, 220)) || `完成与“${issueTitle}”相关的迁移/对齐工作`;
  const outScope1 =
    stripMarkdownToHumanText(compactOneLine(outScope, 220)) ||
    '不做范围台账/方案未列入的扩展项；不自创未被证据证明的接口/字段/枚举/错误码';

  // description 不应堆命令/SQL/实现细节（按当前内置导出规则的 4 段描述要求）
  const acceptanceFocus = '按方案中的验证/回归/门禁要求执行并可复现记录（如构建成功、门禁通过、关键日志可观测）';

  const parts = [
    `现象/影响：${background1}`,
    `目标/期望结果：${goal1}`,
    `验收重点：${compactOneLine(acceptanceFocus, 220)}`,
    `不包含：${outScope1}`,
  ];
  return ensureDescriptionHardRules(parts.join('；'));
}

function buildAcceptanceCriteria(taskBlock) {
  const tasks = extractCheckboxItems(taskBlock.content_lines.join('\n'), 12);
  const cmds = extractInlineCommands(taskBlock.content_lines.join('\n'), 10);
  const parts = [];
  if (tasks.length > 0) parts.push(`完成条目：${tasks.join('；')}`);
  else parts.push('完成条目：按 outputs/task.md（v2）或 task.md（v1）本阶段清单逐项完成（未写明则补充后再执行）');
  if (cmds.length > 0) parts.push(`验证命令：${cmds.join('；')}`);
  else parts.push('验证要求：执行 plan 中明确的构建/门禁/回归步骤，并记录可复现结果');
  return parts.join('；');
}

function buildReviewInitialRequirements() {
  return (
    '对齐方案包真相源口径（v2 默认 manifest/tracks/outputs；v1 兼容 why/how/task）；不引入脑补（证据不足先写待确认/阻塞）；保持向后兼容；' +
    '关键路径可观测（日志/错误提示）；敏感信息脱敏；refs 补齐关键落点（path:line）'
  );
}

function buildReviewRegressionRequirements() {
  return (
    '覆盖核心场景与边界场景回归（正常/失败/无权限/空态/并发/超时等按 plan 约定）；' +
    '验证门禁/构建/测试均可复现；若受限则在 notes 记录 validation_limited 与风险'
  );
}

function ensureUniquePath(p) {
  if (!fs.existsSync(p)) return p;
  const dir = path.dirname(p);
  const ext = path.extname(p);
  const stem = path.basename(p, ext);
  for (let i = 2; i < 99; i++) {
    const cand = path.join(dir, `${stem}_v${i}${ext}`);
    if (!fs.existsSync(cand)) return cand;
  }
  throw new Error(`输出文件名冲突过多：${p}`);
}

function _isFormulaLikeCell(value) {
  const raw = String(value ?? '');
  const trimmedLeading = raw.replace(/^[\t ]+/, '');
  return /^[=+\-@]/.test(trimmedLeading);
}

function _scanFormulaStats(rows, mode) {
  const stats = { sanitized: 0, rejected: 0 };
  for (const row of rows) {
    for (const key of ISSUE_FIELDS) {
      const v = row[key] ?? '';
      if (!_isFormulaLikeCell(v)) continue;
      if (mode === 'reject') stats.rejected += 1;
      else stats.sanitized += 1;
    }
  }
  if (mode === 'reject' && stats.rejected > 0) {
    throw new Error(`检测到 ${stats.rejected} 个 CSV 公式注入风险单元格（strict reject 模式已拒绝导出）`);
  }
  return stats;
}

function _protectFormulaCell(value, mode, stats) {
  const raw = String(value ?? '').replace(/\r\n/g, '\n').replace(/\r/g, '\n');
  if (!_isFormulaLikeCell(raw)) return raw;
  if (mode === 'reject') {
    stats.rejected += 1;
    throw new Error('检测到 CSV 公式注入风险单元格（strict reject）');
  }
  stats.sanitized += 1;
  return `'${raw}`;
}

function csvEscape(value, options) {
  const s = _protectFormulaCell(value, options.formulaMode, options.formulaStats);
  return `"${String(s).replaceAll('"', '""')}"`;
}

function writeCsv(outPath, rows, options) {
  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  const header = ISSUE_FIELDS.map((x) => csvEscape(x, options)).join(',');
  const lines = [header];
  for (const row of rows) {
    const line = ISSUE_FIELDS.map((k) => csvEscape(row[k] ?? '', options)).join(',');
    lines.push(line);
  }
  const content = '\uFEFF' + lines.join('\n') + '\n';
  fs.writeFileSync(outPath, content, { encoding: 'utf8' });
}

function validateRows(rows) {
  const okState = new Set(['未开始', '进行中', '已完成']);
  const okGit = new Set(['未提交', '已提交']);
  rows.forEach((r, idx) => {
    if (!String(r.refs || '').trim()) throw new Error(`第 ${idx + 1} 行 refs 为空（必须可追溯）`);
    for (const k of ['dev_state', 'review_initial_state', 'review_regression_state']) {
      if (!okState.has(r[k])) throw new Error(`第 ${idx + 1} 行 ${k} 非法：${r[k]}`);
    }
    if (!okGit.has(r.git_state)) throw new Error(`第 ${idx + 1} 行 git_state 非法：${r.git_state}`);
  });
}

function _latestDirUnder(base) {
  if (!fs.existsSync(base)) return null;
  const dirs = fs
    .readdirSync(base, { withFileTypes: true })
    .filter((d) => d.isDirectory())
    .map((d) => d.name)
    .sort()
    .reverse();
  if (dirs.length === 0) return null;
  return path.join(base, dirs[0]);
}

function resolvePlanDir(repoRoot, arg) {
  if (arg) {
    const cands = [];
    if (path.isAbsolute(arg)) {
      cands.push(arg);
    } else {
      cands.push(path.resolve(repoRoot, arg));
      cands.push(path.resolve(repoRoot, 'helloagents/plan_v2', arg));
      cands.push(path.resolve(repoRoot, 'helloagents/plan', arg));
    }
    for (const p of cands) {
      if (!fs.existsSync(p)) continue;
      const st = fs.statSync(p);
      return st.isFile() ? path.dirname(p) : p;
    }
    throw new Error(`未找到方案包路径：${arg}`);
  }

  const v2Base = path.resolve(repoRoot, 'helloagents/plan_v2');
  const v1Base = path.resolve(repoRoot, 'helloagents/plan');
  const latestV2 = _latestDirUnder(v2Base);
  const latestV1 = _latestDirUnder(v1Base);

  if (!latestV2 && !latestV1) {
    throw new Error(`未找到方案包目录：${v2Base} 或 ${v1Base}`);
  }
  if (latestV2) return latestV2;
  return latestV1;
}


function printHelp() {
  const script = path.basename(process.argv[1] || 'helloagents_plan_to_issues_csv.mjs');
  console.log(`
用法：
  node ${script} [plan] [options]

参数：
  plan                     方案包目录（支持 helloagents/plan_v2 与 helloagents/plan）或其中任一文件
                           省略时：默认优先在 plan_v2 中自动选择最新目录；无可用 v2 时回退 plan

选项：
  --out <path>             输出路径（默认写入 issues/ 唯一命名快照）
  --priority <P0|P1|P2>     默认 P1
  --prefix <string>        自定义 id 前缀（默认从方案目录推断，如 HA20260116）
  --repo-root <path>       仓库根目录（默认当前目录）
  --area-config <path>     area 识别配置 JSON（默认尝试 helloagents_plan_to_issues_csv.config.json）
  --init-area-config       生成一份“当前仓库”的 area 配置模板（可配合 --force 覆盖）
  --print-area-config      打印“最终生效”的 area 配置（包含 repo 自动探测结果）并退出
  --no-area-autodiscover   关闭 repo 自动探测（仅排查误判时使用）
  --force                  与 --init-area-config 配合，覆盖已存在配置文件
  --split-checkbox         将 ## 标题块中的 checkbox 拆为多行 issues（仅在 outputs/task.md（v2）或 task.md（v1）未使用 ### 子标题时生效）
  --formula-mode <mode>    CSV 注入防护：escape(默认) 或 reject(严格拒绝并退出1)
  --dry-run                只打印将要输出的路径与行数（不写文件）
  --help, -h               显示本帮助

示例：
  node ${script}
  node ${script} "helloagents/plan_v2/<ts>_<feature>"
  node ${script} "helloagents/plan_v2/<ts>_<feature>" --out "issues/<ts>-<slug>.csv"
  node ${script} "helloagents/plan_v2/<ts>_<feature>" --formula-mode reject
  node ${script} --print-area-config
  node ${script} --init-area-config
`.trim());
}

function parseArgs(argv) {
  const args = {
    plan: '',
    out: '',
    priority: 'P1',
    prefix: '',
    repoRoot: '',
    areaConfig: '',
    initAreaConfig: false,
    printAreaConfig: false,
    noAreaAutodiscover: false,
    force: false,
    splitCheckbox: false,
    formulaMode: 'escape',
    dryRun: false,
    help: false,
  };

  const rest = [...argv];
  while (rest.length > 0) {
    const a = rest.shift();
    if (!a) break;
    if (a === '--out') args.out = rest.shift() || '';
    else if (a === '--priority') args.priority = rest.shift() || 'P1';
    else if (a === '--prefix') args.prefix = rest.shift() || '';
    else if (a === '--repo-root') args.repoRoot = rest.shift() || '';
    else if (a === '--area-config') args.areaConfig = rest.shift() || '';
    else if (a === '--init-area-config') args.initAreaConfig = true;
    else if (a === '--print-area-config') args.printAreaConfig = true;
    else if (a === '--no-area-autodiscover') args.noAreaAutodiscover = true;
    else if (a === '--force') args.force = true;
    else if (a === '--split-checkbox') args.splitCheckbox = true;
    else if (a === '--formula-mode') args.formulaMode = (rest.shift() || 'escape').trim().toLowerCase();
    else if (a === '--dry-run') args.dryRun = true;
    else if (a === '--help' || a === '-h') args.help = true;
    else if (a.startsWith('--')) throw new Error(`未知参数：${a}`);
    else if (!args.plan) args.plan = a;
    else throw new Error(`多余参数：${a}`);
  }
  if (!['escape', 'reject'].includes(args.formulaMode)) {
    throw new Error(`--formula-mode 仅支持 escape|reject，当前: ${args.formulaMode}`);
  }
  return args;
}

function resolvePlanSources(repoRoot, planDir) {
  const manifest = path.join(planDir, 'manifest.md');
  const outputsTask = path.join(planDir, 'outputs', 'task.md');
  const outputsWhy = path.join(planDir, 'outputs', 'why.md');
  const outputsHow = path.join(planDir, 'outputs', 'how.md');
  if (fs.existsSync(manifest) && fs.existsSync(outputsTask)) {
    return {
      planVersion: 'v2',
      manifestPath: manifest,
      taskPath: outputsTask,
      whyPath: outputsWhy,
      howPath: outputsHow,
      refsBaseDir: normalizeRelPath(path.relative(repoRoot, path.join(planDir, 'outputs'))),
      statsPath: path.join(planDir, 'issues_stats.txt'),
    };
  }
  return {
    planVersion: 'v1',
    manifestPath: '',
    taskPath: path.join(planDir, 'task.md'),
    whyPath: path.join(planDir, 'why.md'),
    howPath: path.join(planDir, 'how.md'),
    refsBaseDir: normalizeRelPath(path.relative(repoRoot, planDir)),
    statsPath: path.join(planDir, 'issues_stats.txt'),
  };
}

function extractMetadataBlock(content) {
  const meta = {};
  const regex = /^>\s*\*\*@([a-zA-Z0-9_]+):\*\*\s*(.+?)\s*$/gm;
  let match;
  while ((match = regex.exec(String(content || ''))) !== null) {
    meta[String(match[1] || '').trim()] = String(match[2] || '').trim();
  }
  return meta;
}

function normalizeEnum(value) {
  return String(value || '')
    .replaceAll('`', '')
    .trim()
    .split(/[（(]/)[0]
    .trim()
    .toUpperCase();
}

function readManifestMeta(manifestPath) {
  if (!manifestPath || !fs.existsSync(manifestPath)) return {};
  return extractMetadataBlock(fs.readFileSync(manifestPath, 'utf8'));
}

function shouldUseInterfaceMatrixExport(planVersion, manifestMeta) {
  if (planVersion !== 'v2') return false;
  const progressiveDisclosure = normalizeEnum(manifestMeta.progressive_disclosure || '');
  const taskApiGranularity = normalizeEnum(manifestMeta.task_api_granularity || '');
  return progressiveDisclosure !== 'DISABLED' && taskApiGranularity === 'INTERFACE';
}

function normalizeHeaderToken(value) {
  return String(value || '').toLowerCase().replace(/[^a-z0-9一-鿿]+/gu, '');
}

function splitMarkdownTableRow(line) {
  return String(line || '')
    .trim()
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split('|')
    .map((cell) => String(cell || '').trim());
}

function parseHeadingTableRows(filePath, heading) {
  if (!filePath || !fs.existsSync(filePath)) return { headers: [], rows: [] };
  const lines = fs.readFileSync(filePath, 'utf8').split(/\r?\n/);
  const normalizedHeading = String(heading || '').replace(/^##\s+/, '').trim();
  let headingLine = -1;
  for (let i = 0; i < lines.length; i++) {
    const match = String(lines[i] || '').match(/^##\s+(.+?)\s*$/);
    if (match && String(match[1] || '').trim() === normalizedHeading) {
      headingLine = i;
      break;
    }
  }
  if (headingLine < 0) return { headers: [], rows: [] };
  let tableStart = -1;
  for (let i = headingLine + 1; i < lines.length; i++) {
    const raw = String(lines[i] || '');
    if (/^##\s+/.test(raw)) break;
    if (raw.trim().startsWith('|')) {
      tableStart = i;
      break;
    }
  }
  if (tableStart < 0 || tableStart + 1 >= lines.length) return { headers: [], rows: [] };
  const headers = splitMarkdownTableRow(lines[tableStart]);
  const rows = [];
  for (let i = tableStart + 2; i < lines.length; i++) {
    const raw = String(lines[i] || '');
    if (/^##\s+/.test(raw)) break;
    if (!raw.trim()) {
      if (rows.length > 0) break;
      continue;
    }
    if (!raw.trim().startsWith('|')) {
      if (rows.length > 0) break;
      continue;
    }
    const cells = splitMarkdownTableRow(raw);
    const row = { __line: i + 1 };
    headers.forEach((header, idx) => {
      row[header] = cells[idx] || '';
    });
    rows.push(row);
  }
  return { headers, rows };
}

function findMatchingHeader(headers, ...keywordGroups) {
  for (const group of keywordGroups) {
    const tokens = (Array.isArray(group) ? group : [group])
      .map((token) => normalizeHeaderToken(token))
      .filter(Boolean);
    if (tokens.length === 0) continue;
    for (const header of headers) {
      const normalizedHeader = normalizeHeaderToken(header);
      if (tokens.every((token) => normalizedHeader.includes(token))) return header;
    }
  }
  return '';
}

function pickRowValue(headers, row, ...keywordGroups) {
  const header = findMatchingHeader(headers, ...keywordGroups);
  return header ? String(row[header] || '').trim() : '';
}

function normalizeCellValue(value) {
  return String(value || '').replaceAll('`', '').trim();
}

function isUnknownValue(value) {
  const normalized = normalizeCellValue(value);
  if (!normalized) return true;
  if (/\[[^\]]+\]/.test(normalized)) return true;
  return ['待补充', '待确认', '未知', 'N/A'].includes(normalized);
}

function splitRefValues(value) {
  return String(value || '')
    .split(/[、，,;\n]+/)
    .map((item) => normalizeCellValue(item))
    .filter((item, idx, arr) => item && !isUnknownValue(item) && arr.indexOf(item) === idx);
}

function buildInterfaceIssueRows({ repoRoot, planDir, prefix, priority, areaCtx, manifestMeta, taskLookup }) {
  const integrationPath = path.join(planDir, 'tracks', 'integration', 'fe-be-contract.md');
  const backendPath = path.join(planDir, 'tracks', 'backend', 'api-spec.md');
  const frontendPath = path.join(planDir, 'tracks', 'frontend', 'implementation-and-interaction.md');
  const integrationTable = parseHeadingTableRows(integrationPath, '## 接口级四链路矩阵（traceId -> interfaceId -> caseId -> evidenceId）');
  const backendTable = parseHeadingTableRows(backendPath, '## 接口级功能点任务矩阵（单接口单任务，强制）');
  const frontendTable = parseHeadingTableRows(frontendPath, '## 接口级前端联调任务矩阵（用于任务细分）');

  const backendByInterface = new Map();
  for (const row of backendTable.rows) {
    const interfaceId = normalizeCellValue(pickRowValue(backendTable.headers, row, 'interface_id'));
    if (!interfaceId || isUnknownValue(interfaceId)) continue;
    backendByInterface.set(interfaceId, row);
  }
  const frontendByInterface = new Map();
  for (const row of frontendTable.rows) {
    const interfaceId = normalizeCellValue(pickRowValue(frontendTable.headers, row, 'interface_id'));
    if (!interfaceId || isUnknownValue(interfaceId)) continue;
    frontendByInterface.set(interfaceId, row);
  }

  const rows = [];
  let seq = 0;
  for (const row of integrationTable.rows) {
    const interfaceId = normalizeCellValue(pickRowValue(integrationTable.headers, row, 'interface_id'));
    const taskId = normalizeCellValue(pickRowValue(integrationTable.headers, row, 'task_id'));
    if (!interfaceId || isUnknownValue(interfaceId)) continue;
    const methodPath = normalizeCellValue(pickRowValue(integrationTable.headers, row, ['method'], ['path']));
    const traceIds = splitRefValues(pickRowValue(integrationTable.headers, row, 'trace_id_refs'));
    const caseIds = splitRefValues(pickRowValue(integrationTable.headers, row, 'case_id_refs'));
    const evidenceId = normalizeCellValue(pickRowValue(integrationTable.headers, row, 'evidence_id'));
    const releaseGateRefs = splitRefValues(pickRowValue(integrationTable.headers, row, 'release_gate_refs'));
    const backendRow = backendByInterface.get(interfaceId);
    const frontendRow = frontendByInterface.get(interfaceId);
    const matchedTask =
      taskLookup.byInterfaceId.get(interfaceId) ||
      taskLookup.byTaskToken.get(taskId) ||
      taskLookup.byTaskToken.get(interfaceId) ||
      taskLookup.byTraceId.get(traceIds[0] || '') ||
      null;
    const taskStatusChar = matchedTask ? matchedTask.statusChar || ' ' : ' ';
    const pageModule = frontendRow ? normalizeCellValue(pickRowValue(frontendTable.headers, frontendRow, ['页面'], ['模块'])) : '';
    const actionName = frontendRow ? normalizeCellValue(pickRowValue(frontendTable.headers, frontendRow, ['动作'], ['联调'])) : '';

    const titleParts = [];
    if (taskId && !isUnknownValue(taskId)) titleParts.push(`[${taskId}]`);
    titleParts.push(interfaceId);
    if (methodPath && !isUnknownValue(methodPath)) titleParts.push(methodPath);
    const title = sanitizeTitle(titleParts.join(' '));
    const descriptionParts = [
      `按接口级四链路推进 ${interfaceId} 的正式实现与联调`,
      methodPath && !isUnknownValue(methodPath) ? `方法/路径：${methodPath}` : '',
      traceIds.length ? `关联 traceId：${traceIds.join(' / ')}` : '',
      pageModule ? `前端模块：${pageModule}` : '',
      actionName ? `前端动作：${actionName}` : '',
    ].filter(Boolean);
    const acceptanceParts = [
      caseIds.length ? `完成用例绑定：${caseIds.join(' / ')}` : '完成接口级用例绑定并回填 case_id_refs',
      evidenceId && !isUnknownValue(evidenceId) ? `回填证据：${evidenceId}` : '回填 evidence_id 与可执行证据',
      releaseGateRefs.length ? `对齐放行门禁：${releaseGateRefs.join(' / ')}` : '对齐 release-gate 放行条目',
      '保持 backend/frontend/integration 三份 task_id + interface_id 一致',
    ];
    const refs = [
      `${normalizeRelPath(path.relative(repoRoot, integrationPath))}:${row.__line}`,
    ];
    if (backendRow) refs.push(`${normalizeRelPath(path.relative(repoRoot, backendPath))}:${backendRow.__line}`);
    if (frontendRow) refs.push(`${normalizeRelPath(path.relative(repoRoot, frontendPath))}:${frontendRow.__line}`);

    const areaText = [title, methodPath, pageModule, actionName, traceIds.join(' ')].filter(Boolean).join('\n');
    const area = inferArea(areaText, areaCtx);
    let notes = 'export_mode=interface_matrix';
    if (taskStatusChar === 'X') notes = upsertNoteToken(notes, 'blocked_reason', 'exported_from_task_failed');
    if (taskStatusChar === '-') notes = upsertNoteToken(notes, 'skipped_reason', 'exported_from_task_skipped');
    notes = upsertNoteToken(notes, 'task_status', `[${taskStatusChar}]`);
    rows.push({
      id: `${prefix}-${String(seq).padStart(3, '0')}`,
      priority,
      phase: taskId || traceIds[0] || 'IFACE',
      area,
      title: title || interfaceId,
      description: descriptionParts.join('；'),
      acceptance_criteria: acceptanceParts.join('；'),
      test_mcp: defaultTestMcp(area),
      review_initial_requirements: buildReviewInitialRequirements(),
      review_regression_requirements: buildReviewRegressionRequirements(),
      dev_state: mapTaskStatusToDevState(taskStatusChar),
      review_initial_state: '未开始',
      review_regression_state: '未开始',
      git_state: '未提交',
      task_node_id: matchedTask ? matchedTask.taskNodeId : '',
      traceId: traceIds.join(' / '),
      interface_id: interfaceId,
      evidence_id: evidenceId,
      release_gate_refs: releaseGateRefs.join(' / '),
      task_status_snapshot: `[${taskStatusChar}]`,
      status_sync_mode_snapshot: normalizeCellValue(manifestMeta.status_sync_mode || ''),
      status_sync_enabled_snapshot: normalizeCellValue(manifestMeta.status_sync_enabled || ''),
      status_sync_conflict_policy_snapshot: normalizeCellValue(manifestMeta.status_sync_conflict_policy || ''),
      sync_batch_id: '',
      updated_at: '',
      source_mode: 'task->csv_export',
      owner: '',
      refs: refs.join('; '),
      notes,
    });
    seq += 10;
  }
  return rows;
}

function writeIssuesStats(statsPath, payload) {
  const lines = [
    `plan_version=${payload.planVersion}`,
    `task_source=${payload.taskSource}`,
    `export_mode=${payload.exportMode || 'task_headings'}`,
    `heading_count_###=${payload.headingCount}`,
    `issues_rows=${payload.issuesRows}`,
    `split_checkbox=${payload.splitCheckbox ? 'true' : 'false'}`,
    `matched=${payload.headingCount === payload.issuesRows ? 'YES' : 'NO'}`,
    `sanitized_cells=${payload.sanitizedCells}`,
    `rejected_cells=${payload.rejectedCells}`,
  ];
  fs.writeFileSync(statsPath, lines.join('\n') + '\n', { encoding: 'utf8' });
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help) {
    printHelp();
    return;
  }

  const repoRoot = path.resolve(
    args.repoRoot
      ? path.isAbsolute(args.repoRoot)
        ? args.repoRoot
        : path.resolve(process.cwd(), args.repoRoot)
      : process.cwd()
  );

  const areaCtx = buildAreaContext(repoRoot, args);
  if (args.initAreaConfig) {
    if (fs.existsSync(areaCtx.configPath) && !args.force) {
      throw new Error(`配置文件已存在：${areaCtx.configPath}（如需覆盖请加 --force）`);
    }
    const template = {
      ...areaCtx.effectiveCfg,
      __generated_at: new Date().toISOString(),
      __comment: '该文件用于自定义 area 识别（backend/frontend/both）。keywords/path_hints 均为包含匹配，越具体越好。',
    };
    writeInitAreaConfig(areaCtx.configPath, template);
    console.log(areaCtx.configPath);
    return;
  }
  if (args.printAreaConfig) {
    console.log(JSON.stringify({ ...areaCtx.effectiveCfg, __effective_default_area: areaCtx.defaultArea }, null, 2));
    return;
  }

  const planDir = resolvePlanDir(repoRoot, args.plan || '');
  const planDirName = path.basename(planDir);
  const sources = resolvePlanSources(repoRoot, planDir);
  const manifestMeta = readManifestMeta(sources.manifestPath || '');
  const interfaceMode = shouldUseInterfaceMatrixExport(sources.planVersion, manifestMeta);
  const taskPath = sources.taskPath;
  const whyPath = sources.whyPath;
  const howPath = sources.howPath;
  if (!fs.existsSync(taskPath)) throw new Error(`未找到任务源文件：${taskPath}`);

  const readLines = (p) => (fs.existsSync(p) ? fs.readFileSync(p, 'utf8').split(/\r?\n/) : []);
  const taskLines = readLines(taskPath);
  const whyLines = readLines(whyPath);
  const howLines = readLines(howPath);
  const taskLookup = buildTaskNodeLookup(taskLines);

  const blocks = parseTaskBlocks(taskLines);
  const issueBlocks = selectIssueBlocks(blocks);
  const finalIssueBlocks = args.splitCheckbox ? expandIssueBlocksByCheckbox(issueBlocks) : issueBlocks;

  const refsBaseDir = sources.refsBaseDir;
  let taskSourceRel = normalizeRelPath(path.relative(repoRoot, taskPath));
  let headingCount = taskLines.filter((x) => /^###\s+/.test(String(x || ''))).length;
  const slug = toSlug(planDirName);
  const prefix = String(args.prefix || '').trim() || safePrefixFromPlanDir(planDirName);

  let outPath = '';
  if (args.out) {
    outPath = path.isAbsolute(args.out) ? args.out : path.resolve(repoRoot, args.out);
  } else {
    outPath = path.resolve(repoRoot, 'issues', `${nowTs()}-${slug}.csv`);
  }
  outPath = ensureUniquePath(outPath);

  let exportMode = 'task_headings';
  let rows = [];
  if (interfaceMode) {
    rows = buildInterfaceIssueRows({ repoRoot, planDir, prefix, priority: args.priority, areaCtx, manifestMeta, taskLookup });
    if (rows.length > 0) {
      exportMode = 'interface_matrix';
      taskSourceRel = normalizeRelPath(path.relative(repoRoot, path.join(planDir, 'tracks', 'integration', 'fe-be-contract.md')));
      headingCount = rows.length;
    }
  }

  if (rows.length === 0) {
    if (finalIssueBlocks.length === 0) {
      throw new Error(`未从任务源解析到可拆分标题块（${taskPath}），需要至少一个 ## 标题`);
    }
    let seq = 0;
    for (const block of finalIssueBlocks) {
      const phase = block.number || String(Math.floor(seq / 10));
      const area = inferArea(block.raw_heading + '\n' + block.content_lines.join('\n'), areaCtx);
      let issueTitle = String(block.title || '').trim();
      issueTitle = issueTitle.replace(/^\[\s*/, '').replace(/\s*\]$/, '').replace(/^【\s*/, '').replace(/\s*】$/, '').trim();
      if (!issueTitle) issueTitle = String(block.raw_heading || '').trim();
      issueTitle = sanitizeTitle(issueTitle);
      if (!issueTitle) issueTitle = '待补充：任务标题与验收目标';

      const rowId = `${prefix}-${String(seq).padStart(3, '0')}`;
      seq += 10;

      const description = buildDescription({ issueTitle, whyLines, howLines, taskBlock: block });
      const refs = buildRefs({ planRelDir: refsBaseDir, taskBlock: block, whyLines, howLines });
      const taskNodeId = extractTaskNodeId(block.content_lines);
      const taskStatusChar = extractTaskStatusChar(block.content_lines);
      const blockRefs = extractTaskRefs(block.content_lines);
      let notes = '';
      if (taskStatusChar === 'X') notes = upsertNoteToken(notes, 'blocked_reason', 'exported_from_task_failed');
      if (taskStatusChar === '-') notes = upsertNoteToken(notes, 'skipped_reason', 'exported_from_task_skipped');
      notes = upsertNoteToken(notes, 'task_status', `[${taskStatusChar}]`);

      rows.push({
        id: rowId,
        priority: args.priority,
        phase,
        area,
        title: issueTitle,
        description,
        acceptance_criteria: buildAcceptanceCriteria(block),
        test_mcp: defaultTestMcp(area),
        review_initial_requirements: buildReviewInitialRequirements(),
        review_regression_requirements: buildReviewRegressionRequirements(),
        dev_state: mapTaskStatusToDevState(taskStatusChar),
        review_initial_state: '未开始',
        review_regression_state: '未开始',
        git_state: '未提交',
        task_node_id: taskNodeId,
        traceId: '',
        interface_id: '',
        evidence_id: '',
        release_gate_refs: '',
        task_status_snapshot: `[${taskStatusChar}]`,
        status_sync_mode_snapshot: normalizeCellValue(manifestMeta.status_sync_mode || ''),
        status_sync_enabled_snapshot: normalizeCellValue(manifestMeta.status_sync_enabled || ''),
        status_sync_conflict_policy_snapshot: normalizeCellValue(manifestMeta.status_sync_conflict_policy || ''),
        sync_batch_id: '',
        updated_at: '',
        source_mode: 'task->csv_export',
        owner: '',
        refs: [refs, blockRefs.join('; ')].filter(Boolean).join('; '),
        notes,
      });
    }
  }

  validateRows(rows);
  const formulaPreview = _scanFormulaStats(rows, args.formulaMode);

  const summary = {
    planVersion: sources.planVersion,
    taskSource: taskSourceRel,
    exportMode,
    outPath,
    issuesRows: rows.length,
    headingCount,
    splitCheckbox: args.splitCheckbox,
    sanitizedCells: formulaPreview.sanitized,
    rejectedCells: formulaPreview.rejected,
    formulaMode: args.formulaMode,
    statsPath: normalizeRelPath(path.relative(repoRoot, sources.statsPath)),
  };

  if (args.dryRun) {
    console.log(`[dry-run] repo_root: ${repoRoot}`);
    console.log(`[dry-run] plan_dir: ${planDir}`);
    console.log(`[dry-run] plan_version: ${sources.planVersion}`);
    console.log(`[dry-run] task_source: ${taskSourceRel}`);
    console.log(`[dry-run] export_mode: ${exportMode}`);
    console.log(`[dry-run] out: ${outPath}`);
    console.log(`[dry-run] rows: ${rows.length}`);
    console.log(`[dry-run] heading_###: ${headingCount}`);
    console.log(`[dry-run] sanitized_cells: ${summary.sanitizedCells}`);
    console.log(`[dry-run] rejected_cells: ${summary.rejectedCells}`);
    console.log(`HA_EXPORT_SUMMARY:${JSON.stringify(summary)}`);
    return;
  }

  const formulaStats = { sanitized: 0, rejected: 0 };
  writeCsv(outPath, rows, { formulaMode: args.formulaMode, formulaStats });
  summary.sanitizedCells = formulaStats.sanitized;
  summary.rejectedCells = formulaStats.rejected;
  writeIssuesStats(sources.statsPath, summary);

  console.log(outPath);
  console.log(`rows=${rows.length}`);
  console.log(`export_mode=${exportMode}`);
  console.log(`issues_stats=${sources.statsPath}`);
  console.log(`sanitized_cells=${summary.sanitizedCells}`);
  console.log(`rejected_cells=${summary.rejectedCells}`);
  console.log(`HA_EXPORT_SUMMARY:${JSON.stringify(summary)}`);
}

main();
