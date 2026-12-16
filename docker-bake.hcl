variable "DISTRO" {}
variable "PNPM_VERSION" {}
variable "ARCH" { default = "local" }
variable "CI_CACHE" { default = "false" }

group "default" {
  targets = ["images"]
}

target "images" {
  matrix = {
    variant = ["node", "node-dev", "node-aws", "node-aws-dev"]
  }
  name = "${DISTRO}-${variant}"
  dockerfile = "${DISTRO}/${DISTRO}-node.Dockerfile"
  target = variant
  args = { PNPM_VERSION = PNPM_VERSION }
  tags = ["local/${DISTRO}-${variant}:candidate"]
  cache-from = CI_CACHE == "true" ? ["type=gha,scope=${DISTRO}-${ARCH}-${variant}"] : []
  cache-to = CI_CACHE == "true" ? ["type=gha,mode=max,scope=${DISTRO}-${ARCH}-${variant}"] : []
}
