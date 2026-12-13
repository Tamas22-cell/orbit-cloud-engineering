terraform {
  required_version = ">= 1.6"
  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.36"
    }
  }
}
variable "context" {
  type        = string
  description = "Explicit kubeconfig context for an isolated test cluster"
}
variable "image" {
  type        = string
  description = "Published Orbit image pinned by digest"
  validation {
    condition     = can(regex("^.+@sha256:[0-9a-f]{64}$", var.image))
    error_message = "Use an immutable image digest."
  }
}
provider "kubernetes" {
  config_path    = pathexpand("~/.kube/config")
  config_context = var.context
}
resource "kubernetes_namespace_v1" "orbit" {
  metadata { name = "orbit-lab" }
}
resource "kubernetes_manifest" "workload" {
  for_each   = toset(["deployment", "service", "hpa"])
  manifest   = yamldecode(templatefile("${path.module}/${each.key}.yaml", { image = var.image }))
  depends_on = [kubernetes_namespace_v1.orbit]
}
