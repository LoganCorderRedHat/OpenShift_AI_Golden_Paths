// appset-render generates the Applications that the AI Golden Paths ApplicationSets produce for a
// deployments repository checkout, offline, using Argo CD's own template renderer
// (github.com/argoproj/argo-cd/v3 applicationset/utils, the version OpenShift GitOps 1.23 ships).
//
//	go run . BOOTSTRAP_YAML DEPLOYMENTS_REPO_DIR > applications.yaml
//
// The git files generator is emulated: Argo CD lists files with `git ls-files <pattern>`, where
// "*" also matches "/" (no new-globbing flag), applies excludes with the same matcher, parses
// each file as YAML, and adds .path and .values params. That logic mirrors
// applicationset/generators/repo_path_utils.go (release-3.6). Rendering itself is Argo CD's code.
package main

import (
	"bytes"
	"fmt"
	"io/fs"
	"os"
	"path"
	"path/filepath"
	"regexp"
	"sort"
	"strings"

	"github.com/argoproj/argo-cd/v3/applicationset/utils"
	argov1 "github.com/argoproj/argo-cd/v3/pkg/apis/application/v1alpha1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"sigs.k8s.io/yaml"
)

func gitGlob(pattern string) *regexp.Regexp {
	var b strings.Builder
	b.WriteString("^")
	for _, r := range pattern {
		switch r {
		case '*':
			b.WriteString(".*")
		case '?':
			b.WriteString(".")
		default:
			b.WriteString(regexp.QuoteMeta(string(r)))
		}
	}
	b.WriteString("$")
	return regexp.MustCompile(b.String())
}

func listFiles(root string) ([]string, error) {
	var files []string
	err := filepath.WalkDir(root, func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if d.IsDir() && d.Name() == ".git" {
			return filepath.SkipDir
		}
		if !d.IsDir() {
			rel, _ := filepath.Rel(root, p)
			files = append(files, filepath.ToSlash(rel))
		}
		return nil
	})
	sort.Strings(files)
	return files, err
}

func main() {
	if len(os.Args) != 3 {
		fmt.Fprintln(os.Stderr, "usage: appset-render BOOTSTRAP_YAML DEPLOYMENTS_REPO_DIR")
		os.Exit(2)
	}
	raw, err := os.ReadFile(os.Args[1])
	check(err)
	files, err := listFiles(os.Args[2])
	check(err)
	renderer := &utils.Render{}
	var out bytes.Buffer

	for _, doc := range strings.Split(string(raw), "\n---") {
		var probe struct{ Kind string }
		if yaml.Unmarshal([]byte(doc), &probe) != nil || probe.Kind != "ApplicationSet" {
			continue
		}
		var appSet argov1.ApplicationSet
		check(yaml.UnmarshalStrict([]byte(doc), &appSet))
		tmpl := appSet.Spec.Template
		for _, gen := range appSet.Spec.Generators {
			if gen.Git == nil || len(gen.Git.Files) == 0 {
				check(fmt.Errorf("%s: only git files generators are emulated", appSet.Name))
			}
			matched := map[string]bool{}
			for _, f := range gen.Git.Files {
				if !f.Exclude {
					re := gitGlob(f.Path)
					for _, p := range files {
						if re.MatchString(p) {
							matched[p] = true
						}
					}
				}
			}
			for _, f := range gen.Git.Files {
				if f.Exclude {
					re := gitGlob(f.Path)
					for p := range matched {
						if re.MatchString(p) {
							delete(matched, p)
						}
					}
				}
			}
			paths := make([]string, 0, len(matched))
			for p := range matched {
				paths = append(paths, p)
			}
			sort.Strings(paths)
			for _, filePath := range paths {
				content, err := os.ReadFile(filepath.Join(os.Args[2], filePath))
				check(err)
				params := map[string]any{}
				check(yaml.Unmarshal(content, &params))
				dir := path.Dir(filePath)
				params["path"] = map[string]any{
					"path":               dir,
					"basename":           path.Base(dir),
					"filename":           path.Base(filePath),
					"basenameNormalized": utils.SanitizeName(path.Base(dir)),
					"filenameNormalized": utils.SanitizeName(path.Base(filePath)),
					"segments":           strings.Split(dir, "/"),
				}
				values := map[string]any{}
				for k, v := range gen.Git.Values {
					rendered, err := renderer.Replace(v, params, appSet.Spec.GoTemplate, appSet.Spec.GoTemplateOptions)
					check(err)
					values[k] = rendered
				}
				params["values"] = values

				app := &argov1.Application{
					TypeMeta: metav1.TypeMeta{APIVersion: "argoproj.io/v1alpha1", Kind: "Application"},
					ObjectMeta: metav1.ObjectMeta{
						Name: tmpl.Name, Namespace: appSet.Namespace, Labels: tmpl.Labels,
						Annotations: tmpl.Annotations, Finalizers: tmpl.Finalizers,
					},
					Spec: *tmpl.Spec.DeepCopy(),
				}
				rendered, err := renderer.RenderTemplateParams(app, appSet.Spec.SyncPolicy, params,
					appSet.Spec.GoTemplate, appSet.Spec.GoTemplateOptions)
				if err != nil {
					check(fmt.Errorf("%s: %s: %w", appSet.Name, filePath, err))
				}
				if rendered.Annotations == nil {
					rendered.Annotations = map[string]string{}
				}
				rendered.Annotations["test.ai-golden-paths/generated-from"] = appSet.Name + ":" + filePath
				y, err := yaml.Marshal(rendered)
				check(err)
				out.WriteString("---\n")
				out.Write(y)
			}
		}
	}
	os.Stdout.Write(out.Bytes())
}

func check(err error) {
	if err != nil {
		fmt.Fprintln(os.Stderr, "ERROR:", err)
		os.Exit(1)
	}
}
