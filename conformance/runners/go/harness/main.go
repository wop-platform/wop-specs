// QA R3 探针 harness（改造自 /tmp/qa-ui/r2/work/go/harness/main.go）：只经公开入口
// （config.Load / wop.NewClient / wop.NewFromConfig / Do、Execute、BuildRequest+WithServerRoot / config.Validate*）
// 跑网关地址探针，逐路径记录错误原文全文、归一化地址与投递计数（mock transport）。
package main

import (
	"bufio"
	"crypto/rand"
	"crypto/rsa"
	"crypto/x509"
	"encoding/json"
	"encoding/pem"
	"errors"
	"flag"
	"fmt"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strings"

	"github.com/wop-platform/wop-go-sdk"
	sdkconfig "github.com/wop-platform/wop-go-sdk/config"
)

const (
	validRoot = "https://gw.example.com/gateway"
	otherRoot = "https://gw2.example.com/gateway"
	suiteName = "WOP-RSA3072-SHA256"
)

type probe struct {
	ID    string
	Input string
}

type result struct {
	ID     string   `json:"id"`
	Path   string   `json:"path"`
	Input  string   `json:"input"`
	Status string   `json:"status"` // accept | reject | error
	Msg    string   `json:"msg,omitempty"`
	Field  string   `json:"field,omitempty"` // wop.Error.Message / config.Error.Message
	Code   string   `json:"code,omitempty"`
	Norm   []string `json:"norm,omitempty"`
	Calls  int      `json:"calls"`
	Seen   []string `json:"seen,omitempty"`
	After  string   `json:"after,omitempty"`
	Panic  string   `json:"panic,omitempty"`
}

type mock struct {
	calls int
	seen  []string
	fail  string // 命中该 BaseURL 时模拟连接阶段失败（DNS 解析失败），驱动 Failover 投到下一候选
}

func (m *mock) Send(d wop.RequestDraft) (wop.TransportResponse, error) {
	m.calls++
	m.seen = append(m.seen, d.BaseURL)
	if m.fail != "" && d.BaseURL == m.fail {
		return wop.TransportResponse{}, &net.DNSError{Err: "qa mock: no such host", Name: "qa.invalid", IsNotFound: true}
	}
	return wop.TransportResponse{
		StatusCode: 200,
		Headers:    http.Header{"Content-Type": []string{"application/json"}},
		Body:       []byte(`{}`),
	}, nil
}

// classify 拆错误：raw 为 err.Error() 全文；configClass 表示配置类错误（网关地址拒绝走这一类）。
func classify(err error) (raw, field, code string, configClass bool) {
	raw = err.Error()
	var we *wop.Error
	if errors.As(err, &we) {
		return raw, we.Message, fmt.Sprint(we.Code), we.Code == wop.CodeConfiguration
	}
	var ce *sdkconfig.Error
	if errors.As(err, &ce) {
		return raw, ce.Message, "config", true
	}
	return raw, raw, "", false
}

func reject(r *result, err error) {
	raw, field, code, ok := classify(err)
	r.Msg, r.Field, r.Code = raw, field, code
	if ok {
		r.Status = "reject"
	} else {
		r.Status = "error"
	}
}

func readProbes(paths []string) ([]probe, error) {
	var ps []probe
	seen := map[string]bool{}
	for _, p := range paths {
		f, err := os.Open(p)
		if err != nil {
			return nil, err
		}
		sc := bufio.NewScanner(f)
		sc.Buffer(make([]byte, 0, 64*1024), 1024*1024)
		first := true
		for sc.Scan() {
			line := sc.Text()
			if first {
				line = strings.TrimPrefix(line, "\ufeff")
				first = false
			}
			if strings.TrimSpace(line) == "" {
				continue
			}
			parts := strings.SplitN(line, "\t", 2)
			if len(parts) != 2 {
				f.Close()
				return nil, fmt.Errorf("%s: bad line %q", p, line)
			}
			var in string
			if err := json.Unmarshal([]byte(parts[1]), &in); err != nil {
				f.Close()
				return nil, fmt.Errorf("%s: %s: %w", p, parts[0], err)
			}
			if seen[parts[0]] {
				f.Close()
				return nil, fmt.Errorf("duplicate probe id %s", parts[0])
			}
			seen[parts[0]] = true
			ps = append(ps, probe{ID: parts[0], Input: in})
		}
		err = sc.Err()
		f.Close()
		if err != nil {
			return nil, err
		}
	}
	return ps, nil
}

func writeCfg(dir, name string, root any, backups []any) (string, error) {
	m := map[string]any{
		"appKey":             "qa-app",
		"suite":              suiteName,
		"merchantPrivateKey": qa.priv,
		"platformPublicKey":  qa.pub,
	}
	if root != nil {
		m["serverRoot"] = root
	}
	if backups != nil {
		m["backupServerRoots"] = backups
	}
	b, err := json.Marshal(m)
	if err != nil {
		return "", err
	}
	p := filepath.Join(dir, name)
	return p, os.WriteFile(p, b, 0o600)
}

var qa struct {
	priv, pub string
}

func cfgOf(m *mock, root string, backups []string) wop.Config {
	return wop.Config{
		AppKey:             "qa-app",
		SecurityReq:        suiteName,
		MerchantPrivateKey: qa.priv,
		PlatformPublicKey:  qa.pub,
		ServerRoot:         root,
		BackupServerRoots:  backups,
		Transport:          m,
	}
}

type runner struct {
	dir string
	out []result
}

// run 跑单条路径；panic 记为 error 并附 panic 全文。
func (rn *runner) run(id, input, path string, fn func(r *result)) {
	r := result{ID: id, Path: path, Input: input}
	func() {
		defer func() {
			if v := recover(); v != nil {
				r.Panic = fmt.Sprint(v)
				r.Status = "error"
			}
		}()
		fn(&r)
	}()
	sdkconfig.ClearCache()
	rn.out = append(rn.out, r)
}

// finish 构造成功后的投递结果：未投递即失败 → 配置类记 reject、其余记 error；投递过 → accept。
func finish(r *result, m *mock, err error) {
	r.Calls, r.Seen = m.calls, m.seen
	if err != nil && m.calls == 0 {
		reject(r, err)
		return
	}
	r.Status = "accept"
	r.Norm = m.seen
	if err != nil {
		r.After = err.Error()
	}
}

func (rn *runner) runLoad(id, input, path, file string, root any, backups []any, pick func(cfg *sdkconfig.Config) []string) {
	rn.run(id, input, path, func(r *result) {
		fp, err := writeCfg(rn.dir, file, root, backups)
		if err != nil {
			r.Status, r.Msg = "error", "writeCfg: "+err.Error()
			return
		}
		cfg, err := sdkconfig.Load(fp)
		if err != nil {
			reject(r, err)
			return
		}
		r.Status, r.Norm = "accept", pick(&cfg)
	})
}

func (rn *runner) runCtor(id, input, path string, ctor func(wop.Config) (*wop.Client, error), root string, backups []string, failPrimary bool) {
	rn.run(id, input, path, func(r *result) {
		m := &mock{}
		c, err := ctor(cfgOf(m, root, backups))
		if err != nil {
			reject(r, err)
			return
		}
		if failPrimary {
			m.fail = validRoot
		}
		_, err = c.Execute("POST", "/gateway/qa", map[string]any{"qa": id}, wop.Level0)
		finish(r, m, err)
	})
}

func (rn *runner) runValidate(id, input, path string, roots []string) {
	rn.run(id, input, path, func(r *result) {
		if err := sdkconfig.ValidateBackupServerRoots(roots); err != nil {
			reject(r, err)
			return
		}
		r.Status = "accept"
	})
}

func (rn *runner) runProbes(p probe) {
	pickBackups := func(c *sdkconfig.Config) []string { return c.BackupServerRoots }
	// 入口 1：JSON 配置加载的 serverRoot
	rn.runLoad(p.ID, p.Input, "load.serverRoot", p.ID+"-root.json", p.Input, []any{}, func(c *sdkconfig.Config) []string { return []string{c.ServerRoot} })
	// 入口 2：程序化构造（本仓没有 Builder；构造函数 NewClient 与 NewFromConfig 都跑）
	rn.runCtor(p.ID, p.Input, "client.serverRoot", wop.NewClient, p.Input, nil, false)
	rn.runCtor(p.ID, p.Input, "fromconfig.serverRoot", wop.NewFromConfig, p.Input, nil, false)
	// 入口 3：backupServerRoots[0]
	rn.runLoad(p.ID, p.Input, "load.backup[0]", p.ID+"-b0.json", validRoot, []any{p.Input, otherRoot}, pickBackups)
	rn.runCtor(p.ID, p.Input, "client.backup[0]", wop.NewClient, validRoot, []string{p.Input, otherRoot}, true)
	rn.runCtor(p.ID, p.Input, "fromconfig.backup[0]", wop.NewFromConfig, validRoot, []string{p.Input, otherRoot}, true)
	rn.runValidate(p.ID, p.Input, "validate.backup[0]", []string{p.Input, otherRoot})
	// 入口 4：请求级覆盖 WithServerRoot，经 Execute / Do / BuildRequest
	body := map[string]any{"qa": p.ID}
	rn.run(p.ID, p.Input, "request.Execute", func(r *result) {
		m := &mock{}
		c, err := wop.NewClient(cfgOf(m, validRoot, nil))
		if err != nil {
			r.Status, r.Msg = "error", "baseline NewClient: "+err.Error()
			return
		}
		_, err = c.Execute("POST", "/gateway/qa", body, wop.Level0, wop.WithServerRoot(p.Input))
		finish(r, m, err)
	})
	rn.run(p.ID, p.Input, "request.Do", func(r *result) {
		m := &mock{}
		c, err := wop.NewClient(cfgOf(m, validRoot, nil))
		if err != nil {
			r.Status, r.Msg = "error", "baseline NewClient: "+err.Error()
			return
		}
		_, _, err = c.Do("POST", "/gateway/qa", body, wop.Level0, wop.WithServerRoot(p.Input))
		finish(r, m, err)
	})
	rn.run(p.ID, p.Input, "request.BuildRequest", func(r *result) {
		m := &mock{}
		c, err := wop.NewClient(cfgOf(m, validRoot, nil))
		if err != nil {
			r.Status, r.Msg = "error", "baseline NewClient: "+err.Error()
			return
		}
		// BuildRequest 纯计算、从不投递，投递次数恒为 0；接受时归一化地址取草稿 BaseURL
		d, err := c.BuildRequest("POST", "/gateway/qa", body, wop.Level0, wop.WithServerRoot(p.Input))
		r.Calls = m.calls
		if err != nil {
			reject(r, err)
			return
		}
		r.Status, r.Norm = "accept", []string{d.BaseURL}
	})
	// 入口 5：backupServerRoots[1]
	rn.runLoad(p.ID, p.Input, "load.backup[1]", p.ID+"-b1.json", validRoot, []any{otherRoot, p.Input}, pickBackups)
	rn.runCtor(p.ID, p.Input, "client.backup[1]", wop.NewClient, validRoot, []string{otherRoot, p.Input}, true)
	rn.runCtor(p.ID, p.Input, "fromconfig.backup[1]", wop.NewFromConfig, validRoot, []string{otherRoot, p.Input}, true)
	rn.runValidate(p.ID, p.Input, "validate.backup[1]", []string{otherRoot, p.Input})
	// 导出校验函数（程序化校验入口）
	rn.run(p.ID, p.Input, "validate.serverRoot", func(r *result) {
		if err := sdkconfig.ValidateServerRoot(p.Input); err != nil {
			reject(r, err)
			return
		}
		r.Status = "accept"
	})
}

// runSpecial 跑专项：T5 备用网关下标（三份 JSON）与 3.3 空备用项。
func (rn *runner) runSpecial() {
	pickBackups := func(c *sdkconfig.Config) []string { return c.BackupServerRoots }
	bad := "http://gw.example.com/gateway"
	badUI := "https://qa-user:qa-pw@gw.example.com/gateway"
	// T5：首项非法、第二项非法、数组里有类型错误
	for _, c := range []struct{ id string; backups []any }{
		{"t5.first-invalid", []any{bad, otherRoot}},
		{"t5.first-invalid-userinfo", []any{badUI, otherRoot}},
		{"t5.second-invalid", []any{otherRoot, bad}},
		{"t5.second-invalid-userinfo", []any{otherRoot, badUI}},
		{"t5.type-error-second", []any{otherRoot, 123}},
		{"t5.type-error-first", []any{123, otherRoot}},
	} {
		rn.runLoad(c.id, "", "load.json", c.id+".json", validRoot, c.backups, pickBackups)
	}
	// 3.3：空串 / 空白项
	for _, w := range []struct{ name, v string }{{"empty", ""}, {"blank-spaces", "   "}, {"blank-tab", " \t "}} {
		rn.runLoad("backup."+w.name, "", "load.json", "empty-json-"+w.name+".json", validRoot, []any{w.v}, pickBackups)
		rn.runLoad("backup."+w.name, "", "load.json.valid-first", "empty-json-valid-first-"+w.name+".json", validRoot, []any{otherRoot, w.v}, pickBackups)
		rn.runCtor("backup."+w.name, "", "client.new", wop.NewClient, validRoot, []string{w.v}, true)
		rn.runCtor("backup."+w.name, "", "client.new.valid-first", wop.NewClient, validRoot, []string{otherRoot, w.v}, true)
		rn.runCtor("backup."+w.name, "", "client.newfromconfig", wop.NewFromConfig, validRoot, []string{w.v}, true)
		rn.runCtor("backup."+w.name, "", "client.newfromconfig.valid-first", wop.NewFromConfig, validRoot, []string{otherRoot, w.v}, true)
		rn.runValidate("backup."+w.name, "", "validate.backup[0]", []string{w.v})
		rn.runValidate("backup."+w.name, "", "validate.backup[1]", []string{otherRoot, w.v})
	}
	// 基线：不配 / 空数组 / 空切片
	rn.runLoad("backup.none", "", "load.json", "empty-json-none.json", validRoot, nil, pickBackups)
	rn.runLoad("backup.none", "", "load.json.empty-array", "empty-json-empty-array.json", validRoot, []any{}, pickBackups)
	rn.runCtor("backup.none", "", "client.new", wop.NewClient, validRoot, nil, true)
	rn.runCtor("backup.none", "", "client.new.empty-slice", wop.NewClient, validRoot, []string{}, true)
}

func main() {
	probeFiles := flag.String("probes", "", "comma-separated probe files (id<TAB>JSON-string)")
	outPath := flag.String("out", "", "output jsonl")
	workDir := flag.String("dir", "", "scratch dir for generated config files")
	suite := flag.String("suite", "probes", "probes | special")
	flag.Parse()
	if *outPath == "" || *workDir == "" || (*suite == "probes" && *probeFiles == "") {
		fmt.Fprintln(os.Stderr, "usage: harness [-suite probes|special] [-probes a,b] -out out.jsonl -dir workdir")
		os.Exit(2)
	}
	if err := os.MkdirAll(*workDir, 0o700); err != nil {
		panic(err)
	}
	key, err := rsa.GenerateKey(rand.Reader, 3072)
	if err != nil {
		panic(err)
	}
	der, err := x509.MarshalPKCS8PrivateKey(key)
	if err != nil {
		panic(err)
	}
	qa.priv = string(pem.EncodeToMemory(&pem.Block{Type: "PRIVATE KEY", Bytes: der}))
	pubDER, err := x509.MarshalPKIXPublicKey(&key.PublicKey)
	if err != nil {
		panic(err)
	}
	qa.pub = string(pem.EncodeToMemory(&pem.Block{Type: "PUBLIC KEY", Bytes: pubDER}))

	rn := &runner{dir: *workDir}
	var probes []probe
	if *suite == "probes" {
		probes, err = readProbes(strings.Split(*probeFiles, ","))
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
	}
	// harness 自检：基线投递一次、Failover 能切、非 HTTPS 覆盖零投递
	selfOK := true
	rn.run("SELF", validRoot, "self.baseline", func(r *result) {
		m := &mock{}
		c, err := wop.NewClient(cfgOf(m, validRoot, nil))
		if err != nil {
			panic(err)
		}
		_, err = c.Execute("POST", "/gateway/qa", nil, wop.Level0)
		finish(r, m, err)
		selfOK = selfOK && r.Status == "accept" && m.calls == 1 && m.seen[0] == validRoot
	})
	rn.run("SELF", validRoot, "self.failover", func(r *result) {
		m := &mock{fail: validRoot}
		c, err := wop.NewClient(cfgOf(m, validRoot, []string{otherRoot}))
		if err != nil {
			panic(err)
		}
		_, err = c.Execute("POST", "/gateway/qa", nil, wop.Level0)
		finish(r, m, err)
		selfOK = selfOK && r.Status == "accept" && len(m.seen) == 2 && m.seen[0] == validRoot && m.seen[1] == otherRoot
	})
	rn.run("SELF", "http://gw.example.com/gateway", "self.reject-zero-delivery", func(r *result) {
		m := &mock{}
		c, err := wop.NewClient(cfgOf(m, validRoot, nil))
		if err != nil {
			panic(err)
		}
		_, err = c.Execute("POST", "/gateway/qa", nil, wop.Level0, wop.WithServerRoot("http://gw.example.com/gateway"))
		finish(r, m, err)
		selfOK = selfOK && r.Status == "reject" && m.calls == 0
	})
	if *suite == "probes" {
		for _, p := range probes {
			rn.runProbes(p)
		}
	} else {
		rn.runSpecial()
	}
	out, err := os.Create(*outPath)
	if err != nil {
		panic(err)
	}
	defer out.Close()
	enc := json.NewEncoder(out)
	enc.SetEscapeHTML(false)
	for _, r := range rn.out {
		if err := enc.Encode(r); err != nil {
			panic(err)
		}
	}
	fmt.Fprintf(os.Stderr, "suite=%s probes=%d records=%d selfcheck=%v\n", *suite, len(probes), len(rn.out), selfOK)
	if !selfOK {
		os.Exit(3)
	}
}
