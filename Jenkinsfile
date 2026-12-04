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
                        --cov=data_pipeline --cov=backend --cov=frontend --cov=starter \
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
    }

    post {
        always {
            junit allowEmptyResults: true, testResults: 'reports/junit.xml'
            archiveArtifacts allowEmptyArchive: true, artifacts: 'reports/*.xml'
        }
    }
}