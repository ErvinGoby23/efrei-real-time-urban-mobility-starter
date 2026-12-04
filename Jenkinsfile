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
                        --cov=data_pipeline --cov=starter \
                        --cov-report=term \
                        --cov-report=xml:reports/coverage.xml \
                        --cov-fail-under=80
                '''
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