# FlashVSR GradIO Container

Code was initialized from https://github.com/naxci1/ComfyUI-FlashVSR_Stable

Additinal code was mostly implemented by GLM4.7-Flash. This project was my first test project to test vibe coding with open code and selfhosted GLM4.7-Flash. Don't exprect bulletproof code. The basic functions are functional.

## Usage

```ỳaml
apiVersion: helm.toolkit.fluxcd.io/v2
kind: HelmRelease
metadata:
  name: ${APP_NAME}
  namespace: ${APP_NAMESPACE}
spec:
  interval: 10m
  chart:
    spec:
      chart: app-template
      version: 4.0.1
      sourceRef:
        kind: HelmRepository
        name: bjw-s-charts
        namespace: flux-system

  values:
    defaultPodOptions:
      runtimeClassName: "nvidia"
    controllers:
      ${APP_NAME}:
        containers:
          app:
            image:
              repository: git.gpu.lan/r/flashvsr-app
              tag: "latest@sha256:a663773b1d29592d765ebedbb3e2b6b27397d1e8f9e6b0138cf89496e8875d54"
              pullPolicy: Always
            env:
              NVIDIA_VISIBLE_DEVICES: all
              NVIDIA_DRIVER_CAPABILITIES: all

    service:
      webui:
        controller: ${APP_NAME}
        ports:
          http:
            port: 7860

    ingress:
      webui:
        className: traefik
        annotations:
          traefik.ingress.kubernetes.io/router.entrypoints: websecure
        hosts:
          - host: &ingress1 "flashvsr.${SECRET_DOMAIN}"
            paths:
              - path: /
                pathType: Prefix
                service:
                  identifier: webui
                  port: http
        tls:
          - hosts:
              - *ingress1

    persistence:
      data:
        existingClaim: "${APP_NAME}-pvc"
        globalMounts:
          - path: /app/models
```

