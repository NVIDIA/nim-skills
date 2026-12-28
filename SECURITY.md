## Security

NVIDIA is dedicated to the security and trust of our software products and services, including all source code repositories managed through our organization.

If you need to report a security issue, use the contact points below. **Do not report security vulnerabilities through public GitHub issues, discussions, or pull requests.** If a potential security issue is disclosed publicly, NVIDIA maintainers may limit public discussion and redirect the reporter to the private reporting channels.

## Reporting a potential security vulnerability in an NVIDIA product

To report a potential security vulnerability in an NVIDIA product:

- Web: [Report a Security Vulnerability or NVIDIA AI Concern](https://www.nvidia.com/en-us/security/report-vulnerability/)
- Email: [psirt@nvidia.com](mailto:psirt@nvidia.com)
  - NVIDIA encourages encryption with its [public PGP key](https://www.nvidia.com/en-us/security/pgp-key/).
  - Include the affected product or driver and its version or branch, the type of vulnerability, reproduction instructions, proof-of-concept or exploit code when available, and the potential impact.

NVIDIA follows a coordinated vulnerability disclosure process. See the [NVIDIA PSIRT policies](https://www.nvidia.com/en-us/security/psirt-policies/) for details.

## NVIDIA Product Security

For security bulletins, policies, acknowledgements, and reporting resources, visit the [NVIDIA Product Security portal](https://www.nvidia.com/en-us/product-security/).

## Skill security boundaries

### nim-select

The nim-select skill only reads. It sends anonymous HTTPS GET requests to fixed, built-in hosts and nowhere else:

- the NGC API, `api.ngc.nvidia.com` (catalog search, repository records, image lists and the NIM Metadata API);
- the Harbor APIs of the China NIM distributors: `tgcr.turing-agi.com` (which also serves `tgcr-gz.turing-agi.com` images), `resource.turingcm.com` and `io.chancloud.com`;
- the TGC and TuringCM catalogs, `tgc.turing-agi.com` and `nim.turingcm.com`;
- `www.google.com/generate_204`, only from `nimselect.py locate`, as a reachability check that carries no data about the user.
- `www.cloudflare.com/cdn-cgi/trace`, only from `nimselect.py country`, which the agent runs only after the user agrees to a lookup of their country. Cloudflare sees this machine's public IP address and names its country; the skill keeps only the country code.
- Hugging Face, `huggingface.co`: the model's public metadata (`/api/models/ORG/NAME`) and `config.json`, only from `nimselect.py model-free`, for the model the user named. The request is anonymous: no token is read or sent. Hugging Face sees this machine's IP address and the model id (a private model's id is part of the URL).

No environment variable changes these hosts: `NIM_SELECT_NGC_BASE`, `NIM_SELECT_HARBOR_BASE` and `NIM_SELECT_HF_BASE` are ignored, and so are the variables Hugging Face's own tools read (`HF_ENDPOINT`, `HF_TOKEN`). A redirect is not followed, except one hop on huggingface.co to the canonical spelling of a model id, which is checked first (`references/security.md`). `model-free` also reads `config.json` and file sizes in a folder the user names and opens no weight file. Local test servers are injected by test code only.

Inspection finds `nvidia-smi`, `docker` and `kubectl` on the absolute entries of `PATH`; `NIM_SELECT_NVIDIA_SMI`, `NIM_SELECT_DOCKER` and `NIM_SELECT_KUBECTL` are ignored. A remote Docker daemon, set by `DOCKER_HOST` or the Docker context, is detected and not reported as this host's.

The skill writes its files to the private folder `~/.cache/nim-select/`. The folder is created with mode 0700 and each file with mode 0600, written through a temporary file and a rename. A folder that another user owns or can write to is refused. Run the scripts with `python3 -I`.

The environment is still a trusted input:

- `PATH` selects the executables;
- `HOME` selects the output folder;
- `KUBECONFIG` and the Docker settings choose the cluster or daemon, and can run their plugins;
- proxy settings (`HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`) can route or intercept the traffic.

Run these tools only from an environment you trust. `skills/nim-select/references/security.md` has the details.
