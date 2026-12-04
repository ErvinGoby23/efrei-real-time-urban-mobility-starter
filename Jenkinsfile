pipeline {
    agent any

    options {
        skipDefaultCheckout()
        disableConcurrentBuilds()
    }

    triggers {
        pollSCM('H/2 * * * *')
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Preparation') {
            steps {
                sh '''
                    python3 -m venv .venv
                    .venv/bin/pip install --quiet -r requirements.txt
                '''
            }
        }

        stage('Tests') {
            steps {
                sh '''
                    rm -rf reports
                    .venv/bin/python -m pytest \
                        --junitxml=reports/junit.xml \
                        --cov=. \
                        --cov-report=term \
                        --cov-report=xml:reports/coverage.xml \
                        --cov-fail-under=80
                '''
            }
        }

        stage('Analyse SonarQube') {
            environment {
                SCANNER_HOME = tool 'sonar-scanner'
            }
            steps {
                withSonarQubeEnv('sonarqube') {
                    sh '"$SCANNER_HOME/bin/sonar-scanner"'
                }
            }
        }

        stage('Quality Gate') {
            steps {
                timeout(time: 5, unit: 'MINUTES') {
                    waitForQualityGate abortPipeline: true
                }
            }
        }

        stage('Build Docker') {
            steps {
                sh '''
                    TAG=$(git rev-parse --short=7 HEAD)
                    for item in api:backend dashboard:frontend pipeline:data_pipeline; do
                        docker build -t "ervin23/urban-mobility-${item%:*}:$TAG" -f "${item#*:}/Dockerfile" .
                    done
                '''
            }
        }

        stage('Publication Docker Hub') {
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub',
                        usernameVariable: 'DOCKER_USER', passwordVariable: 'DOCKER_TOKEN')]) {
                    sh '''
                        set +x
                        export DOCKER_CONFIG=$(mktemp -d)
                        trap 'rm -rf "$DOCKER_CONFIG"' EXIT
                        echo "$DOCKER_TOKEN" | docker login -u "$DOCKER_USER" --password-stdin
                        TAG=$(git rev-parse --short=7 HEAD)
                        for name in api dashboard pipeline; do
                            docker push "ervin23/urban-mobility-$name:$TAG"
                        done
                    '''
                }
            }
        }

        stage('Deploiement') {
            steps {
                withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
                    sh '''
                        TAG=$(git rev-parse --short=7 HEAD)
                        kubectl apply -f k8s/config.yaml -f k8s/postgres.yaml -f k8s/cassandra.yaml
                        for name in api dashboard pipeline; do
                            sed "s|\\(urban-mobility-$name\\):[a-z0-9]*|\\1:$TAG|" "k8s/$name.yaml" | kubectl apply -f -
                        done
                    '''
                }
            }
        }

        stage('Verification') {
            steps {
                withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
                    sh '''
                        for item in statefulset/postgres statefulset/cassandra deployment/api deployment/dashboard deployment/pipeline; do
                            kubectl rollout status "$item" -n urban-mobility --timeout=600s
                        done
                        kubectl get pods,services,endpointslices -n urban-mobility -o wide
                        curl --fail --silent --show-error --retry 5 --retry-all-errors \\
                            http://host.docker.internal:30501/_stcore/health
                    '''
                }
            }
        }
    }

    post {
        always {
            junit allowEmptyResults: true, testResults: 'reports/junit.xml'
            archiveArtifacts allowEmptyArchive: true, artifacts: 'reports/*.xml'
        }
    }
}